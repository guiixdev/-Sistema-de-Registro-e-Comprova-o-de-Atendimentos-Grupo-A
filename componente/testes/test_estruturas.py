# -*- coding: utf-8 -*-
"""Testes da Pilha e da Fila."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from estruturas import Fila, Pilha  # noqa: E402


def test_pilha_ultimo_a_entrar_primeiro_a_sair():
    p = Pilha()
    for item in ["a", "b", "c"]:
        p.empilhar(item)
    assert len(p) == 3
    assert p.topo() == "c"
    assert p.desempilhar() == "c"
    assert p.desempilhar() == "b"
    assert len(p) == 1


def test_pilha_topo_nao_retira():
    p = Pilha()
    p.empilhar(1)
    assert p.topo() == 1
    assert len(p) == 1


def test_pilha_vazia_da_erro_claro():
    p = Pilha()
    assert p.vazia()
    with pytest.raises(IndexError, match="pilha vazia"):
        p.desempilhar()
    with pytest.raises(IndexError, match="pilha vazia"):
        p.topo()


def test_fila_primeiro_a_entrar_primeiro_a_sair():
    f = Fila()
    for item in ["a", "b", "c"]:
        f.enfileirar(item)
    assert f.primeiro() == "a"
    assert f.desenfileirar() == "a"
    assert f.desenfileirar() == "b"
    assert len(f) == 1
    assert f.como_lista() == ["c"]


def test_fila_vazia_da_erro_claro():
    f = Fila()
    assert f.vazia()
    with pytest.raises(IndexError, match="fila vazia"):
        f.desenfileirar()
    with pytest.raises(IndexError, match="fila vazia"):
        f.primeiro()


def test_como_lista_devolve_copia():
    p = Pilha()
    p.empilhar(1)
    copia = p.como_lista()
    copia.append(2)
    assert len(p) == 1
