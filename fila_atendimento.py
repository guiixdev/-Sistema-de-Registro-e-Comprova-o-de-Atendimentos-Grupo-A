# -*- coding: utf-8 -*-
"""Fila de atendimento da assistente social (RF-03 e RN-06).

Duas filas, cada uma por ordem de chegada:
  prioritaria -> idoso, gestante, pessoa com deficiencia (prioridade legal)
  geral       -> demais pessoas

Chamar o proximo: sai o primeiro da prioritaria; se ela estiver vazia, sai o
primeiro da geral. Como cada grupo fica na sua propria fila, a ordem de
chegada dentro do grupo nunca e quebrada (RN-06).
"""

import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from estruturas import Fila  # noqa: E402

# prioridades legais aceitas (codigo -> descricao para exibir)
PRIORIDADES = {"idoso": "idoso (60 anos ou mais)",
               "gestante": "gestante",
               "deficiencia": "pessoa com deficiencia"}

IDADE_IDOSO = 60


def nova_fila():
    return {"prioritaria": Fila(), "geral": Fila(), "chegadas": 0}


def chegar(fila, pessoa, prioridade="", hora=None):
    """Coloca a pessoa na fila e devolve a ficha de chegada.

    pessoa: nome ou codigo (texto livre, como a recepcao anota).
    prioridade: '' (nenhuma), 'idoso', 'gestante' ou 'deficiencia'.
    hora: datetime da chegada; se nao vier, usa o relogio.
    """
    prioridade = (prioridade or "").strip().lower()
    if prioridade and prioridade not in PRIORIDADES:
        raise ValueError("prioridade %r invalida; use idoso, gestante, deficiencia ou vazio" % prioridade)
    fila["chegadas"] += 1
    ficha = {"ordem": fila["chegadas"], "pessoa": pessoa, "prioridade": prioridade,
             "hora_chegada": (hora or dt.datetime.now()).strftime("%H:%M:%S")}
    if prioridade:
        fila["prioritaria"].enfileirar(ficha)
    else:
        fila["geral"].enfileirar(ficha)
    return ficha


def chamar_proximo(fila):
    """Retira e devolve a proxima ficha, ou None se nao houver ninguem."""
    if not fila["prioritaria"].vazia():
        return fila["prioritaria"].desenfileirar()
    if not fila["geral"].vazia():
        return fila["geral"].desenfileirar()
    return None


def aguardando(fila):
    """Fichas na ordem em que serao chamadas (prioritarias e depois gerais)."""
    return fila["prioritaria"].como_lista() + fila["geral"].como_lista()


def tamanho(fila):
    return len(fila["prioritaria"]) + len(fila["geral"])


def idade(nascimento, referencia=None):
    """Idade em anos completos. nascimento e referencia sao datas."""
    referencia = referencia or dt.date.today()
    anos = referencia.year - nascimento.year
    if (referencia.month, referencia.day) < (nascimento.month, nascimento.day):
        anos -= 1
    return anos


def eh_idoso(nascimento, referencia=None):
    return nascimento is not None and idade(nascimento, referencia) >= IDADE_IDOSO
