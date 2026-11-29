import pytest
from componente.src.sessao import RegistroPresenca, SessaoPresenca

def registro():
    return RegistroPresenca("P001", "OF01", "2026-03-10", "PRESENTE")

def test_registrar_desfazer_refazer():
    s = SessaoPresenca()
    s.registrar(registro())
    assert len(s.listar()) == 1
    assert s.desfazer() is True
    assert len(s.listar()) == 0
    assert s.refazer() is True
    assert len(s.listar()) == 1

def test_nao_desfaz_quando_historico_vazio():
    assert SessaoPresenca().desfazer() is False

def test_situacao_invalida():
    with pytest.raises(ValueError):
        RegistroPresenca("P001", "OF01", "2026-03-10", "OK")
