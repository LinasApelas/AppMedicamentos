"""Chat RAG interativo: python -m syncmed_agent.chat (a partir de ai-agent)."""
import argparse
import asyncio

from openai import APIConnectionError, AuthenticationError, RateLimitError

from .agent import Agent, GroqLLM
from .config import Settings
from .conversations import Conversation
from .knowledge import FAQIndex

HELP = "Comandos: /nova (apagar histórico), /ajuda, /sair."
MAX_QUESTION_LENGTH = 1000


def error_message(error):
    # Não imprime o corpo da resposta do provedor, credenciais ou traceback.
    if isinstance(error, AuthenticationError):
        return "Chave recusada pela Groq. Confira GROQ_API_KEY no .env e reinicie o chat."
    if isinstance(error, RateLimitError):
        return "Limite de uso da Groq atingido. Aguarde a renovação da cota antes de tentar novamente."
    if isinstance(error, APIConnectionError):
        return "Não foi possível conectar à Groq. Confira a conexão e tente novamente."
    if isinstance(error, TimeoutError):
        return "O assistente demorou para responder. Tente novamente."
    return "Não foi possível responder agora. Tente novamente em instantes."


async def run_chat(agent, *, read=input, write=print):
    conversation = Conversation(token="", touched=0)
    write("Assistente SyncMed — chat no terminal")
    write("Ajuda sobre o aplicativo, baseada no FAQ. Não oferece orientação médica.")
    write("Perguntas e contexto são enviados à Groq. Evite informar dados pessoais.")
    write(HELP)
    try:
        while True:
            try:
                question = read("\nVocê: ").strip()
            except EOFError:
                break
            if not question:
                continue
            command = question.casefold()
            if command in ("/sair", "sair", "/exit"):
                break
            if command == "/nova":
                conversation.history.clear()
                write("Nova conversa iniciada. Histórico apagado.")
                continue
            if command == "/ajuda":
                write(HELP)
                continue
            if question.startswith("/"):
                write("Comando desconhecido. " + HELP)
                continue
            if len(question) > MAX_QUESTION_LENGTH:
                write("Escreva uma pergunta com até 1.000 caracteres.")
                continue
            try:
                result, remember = await asyncio.wait_for(
                    agent.answer(question, list(conversation.history)), timeout=50,
                )
            except Exception as error:
                write("Erro: " + error_message(error))
                continue
            write("\nAssistente: " + result["answer"])
            if result["sources"]:
                write("Fontes do FAQ:")
                for source in result["sources"]:
                    write(f"  {source['id']} — página {source['page']}: {source['question']}")
            if remember:
                conversation.remember(question, result["answer"])
    finally:
        conversation.history.clear()
        write("\nConversa encerrada. Histórico apagado.")


async def start_chat():
    try:
        settings = Settings.from_env()
    except ValueError:
        print("Configuração inválida. Confira ai-agent/.env e os valores de .env.example.")
        return 2
    if not settings.api_key:
        print("Configure GROQ_API_KEY em ai-agent/.env antes de iniciar o chat.")
        return 2
    print("Carregando o FAQ e os embeddings locais...")
    try:
        index = await asyncio.to_thread(FAQIndex, settings)
    except Exception:
        print("Não foi possível carregar o FAQ. Execute python -m syncmed_agent.ingest "
              "no ambiente virtual e tente novamente.")
        return 2
    llm = GroqLLM(settings)
    try:
        await run_chat(Agent(index, llm))
    finally:
        await llm.close()
    return 0


def main():
    parser = argparse.ArgumentParser(
        description="Converse com o Assistente SyncMed no terminal usando o FAQ e a Groq.",
        epilog="Execute na pasta ai-agent. Configure GROQ_API_KEY no .env. " + HELP,
    )
    parser.parse_args()
    try:
        return asyncio.run(start_chat())
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
