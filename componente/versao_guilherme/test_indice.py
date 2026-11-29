import pytest
from componente.src.indice import IndiceParticipantes

def test_busca_sem_diferenciar_minusculas():
    i = IndiceParticipantes()
    i.adicionar("p001", {"nome": "Ana"})
    assert i.buscar("P001") == {"nome": "Ana"}

def test_impede_codigo_duplicado():
    i = IndiceParticipantes()
    i.adicionar("P001", {})
    with pytest.raises(ValueError):
        i.adicionar("P001", {})

def test_atualizar_e_remover():
    i = IndiceParticipantes()
    i.adicionar("P001", {"nome": "Ana"})
    i.atualizar("P001", {"nome": "Ana Souza"})
    assert i.buscar("P001")["nome"] == "Ana Souza"
    assert i.remover("P001")
    assert i.buscar("P001") is None
