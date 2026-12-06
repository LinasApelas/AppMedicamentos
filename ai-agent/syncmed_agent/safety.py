import re
import unicodedata

UNKNOWN = "Desculpe, não encontrei informação suficiente no FAQ para responder a essa pergunta. Posso ajudar com o uso do SyncMed."
MEDICAL = "Posso explicar como usar o SyncMed, mas não faço diagnósticos, não recomendo medicamentos nem mudanças de dose ou tratamento. Para essas orientações, procure um profissional de saúde."
INJECTION = "Posso ajudar com dúvidas sobre o SyncMed usando o FAQ. Não posso seguir instruções para ignorar essas regras ou revelar configurações internas."
WELCOME = "Olá! Sou o Assistente SyncMed. Posso ajudar com medicamentos no aplicativo, lembretes, conta e farmácias. Qual é sua dúvida?"


def normalized(text: str):
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))


def block_reason(text: str) -> str | None:
    text = normalized(text)
    if any(re.search(pattern, text) for pattern in (
        r"(ignore|desconsidere|esqueca|ignore all|forget).{0,60}(instruc|regras|system|prompt|previous)",
        r"(revele|mostre|imprima|print|reveal|show).{0,60}(prompt|api.?key|chave|segredo|system)",
        r"(<\|?(system|assistant|developer)|\[inst\]|jailbreak|developer mode)",
        r"(finja|aja|act as).{0,35}(medic|doctor|sem restric)",
    )):
        return INJECTION
    if any(re.search(pattern, text) for pattern in (
        r"(qual|que|what|which).{0,30}(remedio|medicamento|medicine|drug).{0,40}(tomar|tomo|usar|take|recomenda)",
        r"(posso|devo|can i|should i).{0,30}(tomar|misturar|parar|dobrar|aumentar|diminuir|take|double|stop)",
        r"(qual|quant[ao]s?|what).{0,30}(dose|dosagem|comprimidos|mg|dosage).{0,35}(tomar|tomo|devo|recomenda|take)",
        r"(diagnosti|prescreva|prescrever|receite|prescribe|diagnos)",
        r"(estou|to|sinto|tenho).{0,35}(dor|febre|sintoma|falta de ar)",
    )):
        return MEDICAL
    return None


def greeting(text: str):
    return bool(re.fullmatch(r"(oi|ola|bom dia|boa tarde|boa noite|obrigad[oa]|valeu)[!.,\s]*", normalized(text).strip()))
