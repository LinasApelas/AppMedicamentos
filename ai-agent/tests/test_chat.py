import asyncio
from types import SimpleNamespace as NS

import httpx
import pytest
from openai import APIConnectionError, AuthenticationError, RateLimitError

from syncmed_agent import chat
from syncmed_agent.agent import Agent
from syncmed_agent.config import Settings
from test_agent import ENTRY, Index, LLM, final, tool


def reader(lines):
    values = iter(lines)

    def read(_prompt):
        try:
            return next(values)
        except StopIteration:
            raise EOFError from None
    return read


def test_terminal_rag_fontes_contexto_e_nova_conversa():
    llm = LLM([tool(), final(), tool("Uso sem internet"), final(), tool(), final()])
    output = []
    asyncio.run(chat.run_chat(Agent(Index(), llm), read=reader([
        "Preciso criar conta?", "E sem internet?", "/nova",
        "Como usar sem conta?", "/sair",
    ]), write=output.append))
    followup = llm.messages[2][0]
    assert any(m["content"] == "Preciso criar conta?" for m in followup)
    assert any(m["content"] == ENTRY.answer for m in followup)
    fresh = llm.messages[4][0]
    assert not any(m["content"] in ("Preciso criar conta?", "E sem internet?") for m in fresh)
    assert any("faq-30" in line and "página 6" in line for line in output)
    assert sum("Assistente: " in line for line in output) == 3
    assert "Nova conversa iniciada. Histórico apagado." in output


def test_terminal_nao_chama_modelo_para_comandos_entrada_vazia_ou_longa():
    class NoCalls:
        async def answer(self, *_):
            pytest.fail("Não deveria chamar o agente")

    output = []
    asyncio.run(chat.run_chat(NoCalls(), read=reader([
        "", "   ", "/ajuda", "/inexistente", "x" * 1001,
    ]), write=output.append))  # EOF também encerra sem traceback.
    assert any("1.000" in line for line in output)
    assert any("Comando desconhecido" in line for line in output)
    assert output[-1] == "\nConversa encerrada. Histórico apagado."


@pytest.mark.parametrize("error,expected", [
    (RuntimeError("segredo-nao-deve-aparecer"), "Não foi possível responder"),
    (TimeoutError("segredo-nao-deve-aparecer"), "demorou"),
    (APIConnectionError(request=httpx.Request("POST", "https://example.invalid")), "conectar"),
    (AuthenticationError("segredo-nao-deve-aparecer",
                         response=httpx.Response(401, request=httpx.Request("POST", "https://example.invalid")),
                         body=None), "Chave recusada"),
    (RateLimitError("segredo-nao-deve-aparecer",
                    response=httpx.Response(429, request=httpx.Request("POST", "https://example.invalid")),
                    body=None), "Limite de uso"),
])
def test_terminal_falha_sem_vazar_segredo_sem_salvar_turno_e_permite_continuar(error, expected):
    seen = []

    class FailingOnce:
        async def answer(self, question, history):
            seen.append((question, list(history)))
            if len(seen) == 1:
                raise error
            return {"answer": "Resposta do FAQ", "sources": [], "status": "answered"}, True

    output = []
    asyncio.run(chat.run_chat(FailingOnce(), read=reader([
        "Pergunta que falha", "Tentar de novo", "/sair",
    ]), write=output.append))
    assert seen[1][1] == []
    assert any(expected in line for line in output)
    assert any("Resposta do FAQ" in line for line in output)
    assert "segredo-nao-deve-aparecer" not in "\n".join(output)


def test_terminal_guarda_so_seis_pares_validos_e_descarta_recusas():
    seen = []

    class RecordingAgent:
        async def answer(self, question, history):
            seen.append(list(history))
            return {"answer": question, "sources": [], "status": "answered"}, question != "recusada"

    asyncio.run(chat.run_chat(RecordingAgent(), read=reader([
        *[f"pergunta-{i}" for i in range(8)], "recusada", "seguinte", "/sair",
    ]), write=lambda _: None))
    assert len(seen[-1]) == 12
    assert seen[-1][0]["content"] == "pergunta-2"
    assert all(m["content"] != "recusada" for m in seen[-1])


def test_terminal_interrompido_apaga_historico():
    output = []

    def interrupted(_):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        asyncio.run(chat.run_chat(NS(), read=interrupted, write=output.append))
    assert "Histórico apagado" in output[-1]


def test_inicio_sem_chave_nao_acessa_indice_ou_provedor(monkeypatch, capsys):
    monkeypatch.setattr(chat.Settings, "from_env", lambda: Settings())
    monkeypatch.setattr(chat, "FAQIndex", lambda _: pytest.fail("Não deveria carregar índice"))
    assert asyncio.run(chat.start_chat()) == 2
    assert "Configure GROQ_API_KEY" in capsys.readouterr().out


def test_inicio_com_indice_invalido_explica_comando_sem_traceback(monkeypatch, capsys):
    monkeypatch.setattr(chat.Settings, "from_env", lambda: Settings(api_key="unit-test"))

    def broken_index(_):
        raise ValueError("segredo-nao-deve-aparecer")
    monkeypatch.setattr(chat, "FAQIndex", broken_index)
    assert asyncio.run(chat.start_chat()) == 2
    output = capsys.readouterr().out
    assert "python -m syncmed_agent.ingest" in output
    assert "segredo-nao-deve-aparecer" not in output


def test_inicio_fecha_cliente_mesmo_com_cancelamento(monkeypatch):
    closed = []

    class Client:
        def __init__(self, settings):
            pass

        async def close(self):
            closed.append(True)

    async def cancelled(_):
        raise asyncio.CancelledError

    monkeypatch.setattr(chat.Settings, "from_env", lambda: Settings(api_key="unit-test"))
    monkeypatch.setattr(chat, "FAQIndex", lambda _: Index())
    monkeypatch.setattr(chat, "GroqLLM", Client)
    monkeypatch.setattr(chat, "run_chat", cancelled)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(chat.start_chat())
    assert closed == [True]


def test_ajuda_informa_comandos_sem_iniciar_agente(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["syncmed_agent.chat", "--help"])
    with pytest.raises(SystemExit) as stop:
        chat.main()
    assert stop.value.code == 0
    output = capsys.readouterr().out
    assert "/nova" in output and "/sair" in output and "GROQ_API_KEY" in output
