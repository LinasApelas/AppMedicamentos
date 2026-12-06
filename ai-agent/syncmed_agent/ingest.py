from .config import Settings
from .knowledge import build_index

if __name__ == "__main__":
    entries, chunks = build_index(Settings.from_env())
    print(f"FAQ indexado: {entries} perguntas, {chunks} chunks (450 caracteres / overlap 80).")
