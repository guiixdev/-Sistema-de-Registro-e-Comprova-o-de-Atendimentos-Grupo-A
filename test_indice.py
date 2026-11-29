# -*- coding: utf-8 -*-
"""RF-04: localizar participante pelo codigo sem varrer a base."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import indice  # noqa: E402
from carregador import TRATADOS, carregar_csv  # noqa: E402

REGISTROS = [
    {"id": "P1", "oficina": "OF01"},
    {"id": "P2", "oficina": "OF02"},
    {"id": "P3", "oficina": "OF01"},
]


def test_indexar_agrupa_por_chave():
    idx = indice.indexar_por_chave(REGISTROS, "oficina")
    assert set(idx) == {"OF01", "OF02"}
    assert [r["id"] for r in idx["OF01"]] == ["P1", "P3"]


def test_buscar_no_indice_encontra_e_nao_encontra():
    idx = indice.indexar_por_chave(REGISTROS, "id")
    assert indice.buscar_no_indice(idx, "P2") == [REGISTROS[1]]
    assert indice.buscar_no_indice(idx, "P9") == []


def test_indice_e_lista_dao_o_mesmo_resultado_na_base_real():
    participantes = carregar_csv(os.path.join(TRATADOS, "participante.csv"))
    idx = indice.indexar_por_chave(participantes, "id_participante")
    assert len(idx) == len(participantes)          # codigo e unico
    for codigo in ["P001", "P186", participantes[-1]["id_participante"], "P999"]:
        assert indice.buscar_no_indice(idx, codigo) == \
            indice.buscar_em_lista(participantes, "id_participante", codigo)
