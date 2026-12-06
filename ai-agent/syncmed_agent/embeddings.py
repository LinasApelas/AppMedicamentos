"""Embeddings E5 multilíngues locais em ONNX; nenhum texto vai para um provedor."""
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from fastembed import TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType

from .config import ROOT

MODEL = "syncmed-multilingual-e5-small"
# Conversão ONNX pública do intfloat/multilingual-e5-small. Não executa código remoto.
TextEmbedding.add_custom_model(
    model=MODEL, pooling=PoolingType.MEAN, normalization=True, dim=384,
    sources=ModelSource(hf="Xenova/multilingual-e5-small"),
    model_file="onnx/model_quantized.onnx",
)


class PortugueseEmbedding(EmbeddingFunction[Documents]):
    def __init__(self, model_name=MODEL, allow_download=False):
        self.model_name = model_name
        self.model = TextEmbedding(
            model_name=model_name, cache_dir=str(ROOT / "data" / "models"),
            threads=2, local_files_only=not allow_download,
        )

    def __call__(self, input: Documents) -> Embeddings:
        return list(self.model.embed(["passage: " + text for text in input], batch_size=16))

    def embed_query(self, input: Documents) -> Embeddings:
        # Prefixos distintos são parte do treinamento E5, inclusive para português.
        return list(self.model.embed(["query: " + text for text in input], batch_size=16))

    @staticmethod
    def name():
        return "syncmed-e5"

    def get_config(self):
        return {"model_name": self.model_name}

    @staticmethod
    def build_from_config(config):
        return PortugueseEmbedding(config["model_name"])

    def default_space(self):
        return "cosine"
