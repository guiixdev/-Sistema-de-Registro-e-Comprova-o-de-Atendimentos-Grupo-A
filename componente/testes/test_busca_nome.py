# -*- coding: utf-8 -*-
"""RF-05: busca pelo nome com lista ordenada e busca binaria."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import busca  # noqa: E402
from carregador import TRATADOS, carregar_csv, chave  # noqa: E402

PARTICIPANTES = carregar_csv(os.path.join(TRATADOS, "participante.csv"))
POR_NOME = busca.preparar_busca_por_nome(PARTICIPANTES)


def test_binaria_recusa_lista_fora_de_ordem():
    with pytest.raises(ValueError):
        busca.busca_binaria([5, 1, 3], 3)


def test_binaria_lista_vazia_e_extremos():
    assert busca.busca_binaria([], 1) == -1
    assert busca.busca_binaria([1, 3, 5], 1) == 0
    assert busca.busca_binaria([1, 3, 5], 5) == 2


def test_ordenacoes_devolvem_lista_nova():
    original = [3, 1, 2]
    assert busca.ordenacao_por_selecao(original) == [1, 2, 3]
    assert busca.ordenacao_por_insercao(original) == [1, 2, 3]
    assert original == [3, 1, 2]


def test_ordenacoes_com_chave():
    nomes = ["Érica", "ana", "Bruno"]
    assert busca.ordenacao_por_insercao(nomes, chave=chave) == ["ana", "Bruno", "Érica"]
    assert busca.ordenacao_por_selecao(nomes, chave=chave) == ["ana", "Bruno", "Érica"]


def test_lista_por_nome_fica_ordenada():
    assert busca.esta_ordenada(POR_NOME["chaves"])
    assert len(POR_NOME["registros"]) == len(PARTICIPANTES)


def test_busca_por_nome_exato_ignora_acento_e_caixa():
    alvo = PARTICIPANTES[57]
    achados = busca.buscar_por_nome(POR_NOME, "  " + alvo["nome"].upper() + " ")
    assert alvo in achados
    assert busca.buscar_por_nome(POR_NOME, "Nome Que Nao Existe") == []


def test_busca_por_nome_igual_a_varredura_para_todos():
    for p in PARTICIPANTES:
        esperado = [q for q in PARTICIPANTES if chave(q["nome"]) == chave(p["nome"])]
        assert sorted(r["id_participante"] for r in busca.buscar_por_nome(POR_NOME, p["nome"])) == \
            sorted(r["id_participante"] for r in esperado)


@pytest.mark.parametrize("prefixo", ["ana p", "cecilia n", "CECÍLIA", "miguel s", "c", "zzz"])
def test_busca_por_prefixo_igual_a_varredura(prefixo):
    esperado = sorted(p["id_participante"] for p in PARTICIPANTES
                      if chave(p["nome"]).startswith(chave(prefixo)))
    achados = sorted(p["id_participante"] for p in busca.buscar_por_prefixo(POR_NOME, prefixo))
    assert achados == esperado


def test_primeira_posicao():
    assert busca.primeira_posicao(["a", "b", "b", "c"], "b") == 1
    assert busca.primeira_posicao(["a", "b"], "z") == 2
    assert busca.primeira_posicao([], "a") == 0


def test_prefixo_acha_todos_que_comecam_assim():
    achados = busca.buscar_por_prefixo(POR_NOME, "cecilia n")
    assert sorted(p["id_participante"] for p in achados) == ["P097", "P153"]
