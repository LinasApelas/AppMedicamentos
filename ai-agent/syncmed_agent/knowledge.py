"""Extração do FAQ, chunks 450/80 e índice persistente, como no material AV2."""
import hashlib
import re
import unicodedata
from dataclasses import dataclass

from pypdf import PdfReader
from .config import Settings

CHUNK_SIZE = 450
OVERLAP = 80
CHUNK_TOP_K = 2
QUESTION_TOP_K = 4
EMBEDDING_MODEL = "syncmed-multilingual-e5-small"
INDEX_VERSION = "syncmed-faq-v4-450-80-e5-questions-and-chunks"


@dataclass(frozen=True)
class Entry:
    id: str
    question: str
    answer: str
    page: int

    @property
    def text(self):
        return f"{self.question}\n{self.answer}"

    def source(self):
        return {"id": self.id, "question": self.question, "page": self.page}


def clean_page(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    return "\n".join(line.strip() for line in text.splitlines() if not (
        line.strip() in {"SyncMed", "FAQ E MANUAL DE REGRAS DO SISTEMA"}
        or line.strip().startswith("Versão do documento:")
        or re.fullmatch(r"\d+\s*/\s*\d+", line.strip())
    ))


def read_faq(path) -> list[Entry]:
    entries = []
    for page_number, page in enumerate(PdfReader(path).pages, 1):
        text = clean_page(page.extract_text() or "")
        questions = list(re.finditer(r"(?m)^(\d{2,3})\.\s+(.+?\?)\s*\n", text))
        for index, match in enumerate(questions):
            end = questions[index + 1].start() if index + 1 < len(questions) else len(text)
            answer = " ".join(text[match.end():end].split())
            entries.append(Entry(f"faq-{int(match[1]):02}", " ".join(match[2].split()), answer, page_number))
    if not entries or any(not item.answer for item in entries):
        raise ValueError("FAQ vazio ou sem respostas. Use perguntas numeradas: 01. Pergunta?")
    if len({e.id for e in entries}) != len(entries):
        raise ValueError("O FAQ contém perguntas com números repetidos.")
    return entries


def chunks(text: str):
    for start in range(0, len(text), CHUNK_SIZE - OVERLAP):
        yield text[start:start + CHUNK_SIZE]
        if start + CHUNK_SIZE >= len(text):
            break


def fingerprint(settings: Settings):
    return hashlib.sha256(settings.pdf_path.read_bytes() + INDEX_VERSION.encode()).hexdigest()


def client_and_embedding(settings: Settings, allow_download=False):
    import chromadb
    from chromadb.config import Settings as ChromaSettings
    from .embeddings import PortugueseEmbedding
    return chromadb.PersistentClient(
        path=str(settings.index_path), settings=ChromaSettings(anonymized_telemetry=False)
    ), PortugueseEmbedding(EMBEDDING_MODEL, allow_download=allow_download)


def build_index(settings: Settings):
    entries = read_faq(settings.pdf_path)
    digest = fingerprint(settings)
    client, embedding = client_and_embedding(settings, allow_download=True)
    collection = client.get_or_create_collection(
        name="faq_" + digest[:24], embedding_function=embedding,
        metadata={"hnsw:space": "cosine", "fingerprint": digest}
    )
    ids, documents, metadata = [], [], []
    chunk_count = 0
    for entry in entries:
        # Perguntas curtas evitam que respostas longas/genéricas dominem a busca.
        ids.append(f"{entry.id}-question")
        documents.append(entry.question)
        metadata.append({"entry_id": entry.id, "page": entry.page, "kind": "question"})
        for index, chunk in enumerate(chunks(entry.text)):
            ids.append(f"{entry.id}-{index}")
            documents.append(chunk)
            metadata.append({"entry_id": entry.id, "page": entry.page, "kind": "chunk"})
            chunk_count += 1
    for start in range(0, len(ids), 64):
        collection.upsert(ids=ids[start:start + 64], documents=documents[start:start + 64],
                          metadatas=metadata[start:start + 64])
    collection.modify(metadata={"fingerprint": digest, "ready": True})
    return len(entries), chunk_count


class FAQIndex:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.entries = {entry.id: entry for entry in read_faq(settings.pdf_path)}
        self.client, embedding = client_and_embedding(settings)
        digest = fingerprint(settings)
        self.collection = self.client.get_collection("faq_" + digest[:24], embedding_function=embedding)
        if not self.collection.metadata.get("ready") or not self.collection.count():
            raise ValueError("Índice incompleto. Execute python -m syncmed_agent.ingest.")

    def search(self, query: str) -> list[Entry]:
        # Busca por intenção na pergunta, além do conteúdo da resposta.
        # O prefixo ajuda dúvidas sobre o app, mas pode esconder paráfrases;
        # por isso consultamos também a pergunta original, sem o prefixo.
        scoped_query = query if "syncmed" in query.casefold() else f"SyncMed: {query}"
        questions = self.collection.query(
            query_texts=[query], where={"kind": "question"},
            n_results=min(QUESTION_TOP_K, len(self.entries)), include=["metadatas", "distances"],
        )
        chunks_found = self.collection.query(
            query_texts=list(dict.fromkeys([query, scoped_query])), where={"kind": "chunk"},
            n_results=min(CHUNK_TOP_K, len(self.entries)), include=["metadatas", "distances"],
        )
        selected = {}
        for result in (questions, chunks_found):
            for metadata_row, distance_row in zip(result["metadatas"], result["distances"]):
                for metadata, distance in zip(metadata_row, distance_row):
                    if distance <= self.settings.max_distance:
                        entry = self.entries[metadata["entry_id"]]
                        selected[entry.id] = entry
        # Até 8 candidatos únicos; a LLM seleciona até 2 respostas completas do FAQ.
        return list(selected.values())
