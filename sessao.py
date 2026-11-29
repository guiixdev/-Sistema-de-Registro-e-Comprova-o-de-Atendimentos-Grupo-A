# -*- coding: utf-8 -*-
"""Sessao de lancamento de presenca com desfazer e refazer (RF-02).

A sessao e um dicionario com duas pilhas:
  feitos    -> lancamentos valendo, o ultimo no topo
  desfeitos -> lancamentos desfeitos, prontos para refazer

desfazer: tira do topo de feitos e poe em desfeitos.
refazer:  tira do topo de desfeitos e volta para feitos.
Um lancamento novo esvazia desfeitos: depois de lancar outra coisa, o que
foi desfeito nao pode mais voltar (mesmo comportamento de um editor de texto).
"""

import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from carregador import normalizar_data, normalizar_presenca  # noqa: E402
from estruturas import Pilha  # noqa: E402


def nova_sessao():
    return {"feitos": Pilha(), "desfeitos": Pilha()}


def lancar(sessao, id_participante, id_oficina, data, presenca, registrado_por=""):
    """Registra um lancamento na sessao e devolve o dicionario lancado.

    A presenca passa pela mesma tabela de equivalencia da carga (RN-01):
    'P', 'x', '1' viram 'presente', e assim por diante. Marca sem
    equivalencia, data invalida ou lancamento repetido na sessao (RN-03)
    levantam ValueError e nada e empilhado.
    """
    valor = normalizar_presenca(presenca)
    if valor == "indefinido":
        raise ValueError("presenca %r fora do dominio (presente, falta, justificada)" % (presenca,))
    dia = normalizar_data(data)
    if dia is None:
        raise ValueError("data %r nao reconhecida" % (data,))
    for item in lancamentos(sessao):
        if (item["id_participante"], item["id_oficina"], item["data_encontro"]) == \
                (id_participante, id_oficina, dia.isoformat()):
            raise ValueError("RN-03: %s ja tem lancamento na %s em %s nesta sessao"
                             % (id_participante, id_oficina, dia.strftime("%d/%m/%Y")))
    item = {"id_participante": id_participante, "id_oficina": id_oficina,
            "data_encontro": dia.isoformat(), "presenca": valor,
            "registrado_por": registrado_por,
            "registrado_em": dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    sessao["feitos"].empilhar(item)
    sessao["desfeitos"] = Pilha()   # lancamento novo invalida o refazer
    return item


def desfazer(sessao):
    """Desfaz o ultimo lancamento. Devolve o item desfeito ou None se nao houver."""
    if sessao["feitos"].vazia():
        return None
    item = sessao["feitos"].desempilhar()
    sessao["desfeitos"].empilhar(item)
    return item


def refazer(sessao):
    """Refaz o ultimo desfeito. Devolve o item refeito ou None se nao houver."""
    if sessao["desfeitos"].vazia():
        return None
    item = sessao["desfeitos"].desempilhar()
    sessao["feitos"].empilhar(item)
    return item


def lancamentos(sessao):
    """Lancamentos que estao valendo, na ordem em que foram feitos."""
    return sessao["feitos"].como_lista()


def pode_desfazer(sessao):
    return not sessao["feitos"].vazia()


def pode_refazer(sessao):
    return not sessao["desfeitos"].vazia()
