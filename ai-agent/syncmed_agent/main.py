import asyncio
import logging
import time
from collections import deque
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .agent import Agent, GroqLLM
from .config import Settings
from .conversations import Conversations
from .knowledge import FAQIndex

log = logging.getLogger("syncmed.assistant")


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    message: str = Field(min_length=1, max_length=1000)
    conversation_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{43}$")


class ForgetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


class Source(BaseModel):
    id: str
    question: str
    page: int


class ChatResponse(BaseModel):
    conversation_id: str
    answer: str
    sources: list[Source]
    status: str


class RequestLimits:
    """Limita corpo real (inclusive chunked), IPs em memória e taxa antes da validação."""
    def __init__(self, app, per_minute):
        self.app, self.per_minute = app, per_minute
        self.buckets = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["method"] == "POST":
            now = time.monotonic()
            self.buckets = {k: v for k, v in self.buckets.items() if v and v[-1] > now - 60}
            ip = (scope.get("client") or ("unknown",))[0]
            bucket = self.buckets.get(ip)
            if (bucket is None and len(self.buckets) >= 2000):
                return await JSONResponse({"detail": "Serviço ocupado."}, 503)(scope, receive, send)
            bucket = self.buckets.setdefault(ip, deque())
            while bucket and bucket[0] <= now - 60:
                bucket.popleft()
            if len(bucket) >= self.per_minute:
                return await JSONResponse({"detail": "Aguarde um minuto antes de enviar novamente."}, 429,
                                          headers={"Retry-After": "60"})(scope, receive, send)
            bucket.append(now)
            data = bytearray()
            while True:
                event = await receive()
                if event["type"] == "http.disconnect":
                    return
                data.extend(event.get("body", b""))
                if len(data) > 8192:
                    return await JSONResponse({"detail": "Mensagem muito grande."}, 413)(scope, receive, send)
                if not event.get("more_body"):
                    break
            delivered = False

            async def bounded_receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": bytes(data), "more_body": False}
                return await receive()
            return await self.app(scope, bounded_receive, send)
        return await self.app(scope, receive, send)


def create_app(settings=None, agent=None):
    settings = settings or Settings.from_env()
    sessions = Conversations(settings.ttl_seconds, settings.max_conversations)
    slots = asyncio.Semaphore(4)

    @asynccontextmanager
    async def lifespan(app):
        llm = None
        app.state.agent = agent
        if agent is None and settings.api_key:
            try:
                index = await asyncio.to_thread(FAQIndex, settings)
                llm = GroqLLM(settings)
                app.state.agent = Agent(index, llm)
            except Exception as error:
                # Nunca registra chave, pergunta, resposta ou exceção do provedor.
                log.warning("Assistente indisponível; confira o índice e a configuração (%s).", type(error).__name__)

        async def cleanup():
            while True:
                await asyncio.sleep(30)
                sessions.prune()
        task = asyncio.create_task(cleanup())
        try:
            yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            sessions.items.clear()
            if llm:
                await llm.close()

    app = FastAPI(title="Assistente SyncMed", version="1.0.0", lifespan=lifespan)
    app.state.sessions = sessions
    app.add_middleware(RequestLimits, per_minute=settings.requests_per_minute)
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
                       allow_credentials=False)

    @app.get("/health")
    async def health(request: Request):
        ready = request.app.state.agent is not None
        return JSONResponse({"status": "ok" if ready else "unavailable"},
                            status_code=200 if ready else 503, headers={"Cache-Control": "no-store"})

    @app.post("/chat", response_model=ChatResponse)
    async def chat(body: ChatRequest, request: Request):
        current_agent = request.app.state.agent
        if current_agent is None:
            raise HTTPException(503, "O assistente está indisponível. Tente novamente mais tarde.")
        conversation = sessions.get(body.conversation_id)
        if conversation.lock.locked():
            raise HTTPException(409, "Aguarde a resposta anterior.")
        if slots.locked():
            if not body.conversation_id:
                sessions.forget(conversation.token)
            raise HTTPException(503, "O assistente está ocupado. Tente novamente em instantes.")
        async with conversation.lock, slots:
            try:
                async with asyncio.timeout(50):
                    result, remember = await current_agent.answer(body.message, list(conversation.history))
                if conversation.deleted:
                    raise HTTPException(410, "Esta conversa foi encerrada.")
                if remember:
                    conversation.remember(body.message, result["answer"])
                conversation.touched = sessions.clock()
                return JSONResponse({"conversation_id": conversation.token, **result},
                                    headers={"Cache-Control": "no-store"})
            except HTTPException:
                raise
            except Exception as error:
                if not body.conversation_id:
                    sessions.forget(conversation.token)
                log.warning("Falha no assistente (%s).", type(error).__name__)
                raise HTTPException(503, "Não foi possível consultar o assistente. Tente novamente em instantes.") from None

    @app.post("/conversations/forget", status_code=204)
    async def forget(body: ForgetRequest):
        # Token aleatório funciona como segredo da conversa; não há listagem ou leitura pública.
        sessions.forget(body.conversation_id)

    return app


app = create_app()
