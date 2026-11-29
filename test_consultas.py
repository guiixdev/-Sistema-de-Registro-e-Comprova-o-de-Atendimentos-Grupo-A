import pytest
from componente.src.consultas import resumo_trimestral

def test_resumo_trimestral():
    dados = [
        {"data": "2026-01-10", "situacao": "PRESENTE"},
        {"data": "2026-02-10", "situacao": "FALTA"},
        {"data": "2026-04-10", "situacao": "PRESENTE"},
    ]
    r = resumo_trimestral(dados, 2026, 1)
    assert r["total_registros"] == 2
    assert r["presentes"] == 1
    assert r["faltas"] == 1
    assert r["taxa_presenca_pct"] == 50.0

def test_trimestre_invalido():
    with pytest.raises(ValueError):
        resumo_trimestral([], 2026, 5)
