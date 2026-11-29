# -*- coding: utf-8 -*-
"""RF-03 e RN-06: ordem de chegada com prioridade legal, sem quebrar a ordem do grupo."""

import datetime as dt
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import fila_atendimento as fa  # noqa: E402


def chamar_todos(fila):
    ordem = []
    while True:
        ficha = fa.chamar_proximo(fila)
        if ficha is None:
            return ordem
        ordem.append(ficha["pessoa"])


def test_sem_prioridade_e_ordem_de_chegada():
    fila = fa.nova_fila()
    for pessoa in ["Ana", "Bia", "Caio"]:
        fa.chegar(fila, pessoa)
    assert chamar_todos(fila) == ["Ana", "Bia", "Caio"]


def test_prioridade_passa_na_frente_e_mantem_ordem_dentro_do_grupo():
    fila = fa.nova_fila()
    fa.chegar(fila, "Ana")
    fa.chegar(fila, "Dona Rosa", "idoso")
    fa.chegar(fila, "Bia")
    fa.chegar(fila, "Carla", "gestante")
    fa.chegar(fila, "Caio")
    fa.chegar(fila, "Jose", "deficiencia")
    assert chamar_todos(fila) == ["Dona Rosa", "Carla", "Jose", "Ana", "Bia", "Caio"]


def test_prioritario_que_chega_depois_passa_quem_ainda_espera():
    fila = fa.nova_fila()
    fa.chegar(fila, "Ana")
    fa.chegar(fila, "Bia")
    assert fa.chamar_proximo(fila)["pessoa"] == "Ana"
    fa.chegar(fila, "Dona Rosa", "idoso")
    assert fa.chamar_proximo(fila)["pessoa"] == "Dona Rosa"
    assert fa.chamar_proximo(fila)["pessoa"] == "Bia"


def test_ficha_registra_ordem_e_hora_de_chegada():
    fila = fa.nova_fila()
    fa.chegar(fila, "Ana", hora=dt.datetime(2026, 11, 26, 8, 5, 0))
    ficha = fa.chegar(fila, "Dona Rosa", "idoso", hora=dt.datetime(2026, 11, 26, 8, 7, 30))
    assert ficha["ordem"] == 2
    assert ficha["hora_chegada"] == "08:07:30"
    assert [f["pessoa"] for f in fa.aguardando(fila)] == ["Dona Rosa", "Ana"]
    assert fa.tamanho(fila) == 2


def test_fila_vazia_devolve_none():
    assert fa.chamar_proximo(fa.nova_fila()) is None


def test_prioridade_invalida():
    with pytest.raises(ValueError):
        fa.chegar(fa.nova_fila(), "Ana", "vip")


def test_idoso_a_partir_de_60_anos():
    ref = dt.date(2026, 11, 26)
    assert fa.eh_idoso(dt.date(1966, 11, 26), ref)
    assert not fa.eh_idoso(dt.date(1966, 11, 27), ref)
    assert not fa.eh_idoso(None, ref)
