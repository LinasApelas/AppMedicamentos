"""Integração real local: requer python -m syncmed_agent.ingest; nenhuma chave de API."""
import pytest
from syncmed_agent.config import Settings
from syncmed_agent.knowledge import FAQIndex


@pytest.fixture(scope="module")
def index():
    if not Settings().index_path.exists():
        pytest.skip("Execute python -m syncmed_agent.ingest para preparar os embeddings reais.")
    return FAQIndex(Settings())


@pytest.mark.semantic
@pytest.mark.parametrize("query,expected", [
    ("Como eu cadastro um medicamento?", "faq-16"),
    ("Como cadastro um medicamento?", "faq-16"),
    ("como eu cadastro um medicamento", "faq-16"),
    ("Como eu adiciono um remedio?", "faq-16"),
    ("Quero registrar um remédio", "faq-16"),
    ("Como faço para colocar meus remédios no aplicativo?", "faq-16"),
    ("Onde eu incluo um novo medicamento?", "faq-16"),
    ("Como altero um remédio que já cadastrei?", "faq-21"),
    ("Como removo um medicamento?", "faq-21"),
    ("Onde encontro uma farmácia por aqui?", "faq-08"),
    ("Como crio uma conta?", "faq-31"),
    ("Como adiciono um medicamento?", "faq-16"),
    ("É obrigatório me cadastrar para utilizar o aplicativo?", "faq-30"),
    ("Como encontro farmácias perto de mim?", "faq-08"),
    ("Como editar ou apagar um medicamento?", "faq-21"),
    ("Os dados do visitante são transferidos quando entro na conta?", "faq-32"),
    ("Consigo usar o aplicativo sem internet?", "faq-60"),
    ("Meu alarme não apareceu depois de salvar. O que faço?", "faq-58"),
    ("O que fazem Já tomei, Adiar 5 minutos e Dispensar?", "faq-27"),
])
def test_perguntas_e_parafrases(index, query, expected):
    found = index.search(query)
    ids = [e.id for e in found]
    assert expected in ids
    assert len(ids) == len(set(ids)) <= 8
    assert all(e.answer == index.entries[e.id].answer for e in found)
