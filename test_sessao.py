# -*- coding: utf-8 -*-
"""RF-02: desfazer e refazer lancamentos de presenca com duas pilhas."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import sessao as ss  # noqa: E402


def lancar_tres(s):
    ss.lancar(s, "P001", "OF01", "06/10/2025", "presente")
    ss.lancar(s, "P002", "OF01", "06/10/2025", "falta")
    ss.lancar(s, "P003", "OF01", "06/10/2025", "justificada")


def codigos(s):
    return [l["id_participante"] for l in ss.lancamentos(s)]


def test_lancar_guarda_na_ordem():
    s = ss.nova_sessao()
    lancar_tres(s)
    assert codigos(s) == ["P001", "P002", "P003"]
    assert ss.lancamentos(s)[0]["data_encontro"] == "2025-10-06"


def test_desfazer_tira_o_ultimo():
    s = ss.nova_sessao()
    lancar_tres(s)
    desfeito = ss.desfazer(s)
    assert desfeito["id_participante"] == "P003"
    assert codigos(s) == ["P001", "P002"]


def test_refazer_devolve_o_desfeito():
    s = ss.nova_sessao()
    lancar_tres(s)
    ss.desfazer(s)
    ss.desfazer(s)
    assert codigos(s) == ["P001"]
    assert ss.refazer(s)["id_participante"] == "P002"
    assert ss.refazer(s)["id_participante"] == "P003"
    assert codigos(s) == ["P001", "P002", "P003"]
    assert ss.refazer(s) is None


def test_novo_lancamento_limpa_o_refazer():
    s = ss.nova_sessao()
    lancar_tres(s)
    ss.desfazer(s)
    assert ss.pode_refazer(s)
    ss.lancar(s, "P004", "OF01", "06/10/2025", "presente")
    assert not ss.pode_refazer(s)
    assert ss.refazer(s) is None
    assert codigos(s) == ["P001", "P002", "P004"]


def test_desfazer_sessao_vazia_nao_quebra():
    s = ss.nova_sessao()
    assert ss.desfazer(s) is None
    assert ss.refazer(s) is None


def test_presenca_passa_pela_equivalencia_rn01():
    s = ss.nova_sessao()
    assert ss.lancar(s, "P001", "OF01", "2025-10-06", "P")["presenca"] == "presente"
    with pytest.raises(ValueError):
        ss.lancar(s, "P002", "OF01", "2025-10-06", "-")
    assert len(ss.lancamentos(s)) == 1


def test_mesmo_participante_oficina_e_data_na_sessao_rn03():
    s = ss.nova_sessao()
    ss.lancar(s, "P001", "OF01", "06/10/2025", "presente")
    with pytest.raises(ValueError, match="RN-03"):
        ss.lancar(s, "P001", "OF01", "2025-10-06", "falta")


def test_desfeito_pode_ser_lancado_de_novo():
    s = ss.nova_sessao()
    ss.lancar(s, "P001", "OF01", "06/10/2025", "presente")
    ss.desfazer(s)
    ss.lancar(s, "P001", "OF01", "06/10/2025", "falta")
    assert ss.lancamentos(s)[0]["presenca"] == "falta"
