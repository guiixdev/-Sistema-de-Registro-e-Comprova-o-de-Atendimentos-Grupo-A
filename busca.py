# -*- coding: utf-8 -*-
"""Busca e ordenacao — semanas 11 e 12.

Parte 1: funcoes gerais sobre listas (linear, binaria, selecao, insercao).
Parte 2: busca de participante pelo nome (RF-05), usando a lista ordenada
pela chave do nome e a busca binaria escrita a mao (sem bisect).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from carregador import chave as chave_texto  # noqa: E402


def _identidade(item):
    return item


# ---------------------------------------------------------------------------
# Parte 1 - funcoes gerais
# ---------------------------------------------------------------------------
def busca_linear(lista, alvo):
    """Percorre item a item. Devolve o indice ou -1."""
    for i in range(len(lista)):
        if lista[i] == alvo:
            return i
    return -1


def esta_ordenada(lista, chave=None):
    """True se cada item e menor ou igual ao seguinte."""
    k = chave or _identidade
    for i in range(1, len(lista)):
        if k(lista[i - 1]) > k(lista[i]):
            return False
    return True


def busca_binaria(lista_ordenada, alvo, conferir_ordem=True):
    """Corta o intervalo ao meio a cada passo. Devolve o indice ou -1.

    Pre-condicao: a lista precisa estar ordenada. Verifique isso.

    A conferencia percorre a lista inteira (O(n)), entao custa mais que a
    propria busca (O(log n)). Quem acabou de ordenar a lista com as funcoes
    deste modulo pode passar conferir_ordem=False; e o que a medicao faz.
    """
    if conferir_ordem and not esta_ordenada(lista_ordenada):
        raise ValueError("busca_binaria exige lista ordenada; ordene antes de buscar")
    inicio, fim = 0, len(lista_ordenada) - 1
    while inicio <= fim:
        meio = (inicio + fim) // 2
        if lista_ordenada[meio] == alvo:
            return meio
        if lista_ordenada[meio] < alvo:
            inicio = meio + 1
        else:
            fim = meio - 1
    return -1


def ordenacao_por_selecao(lista, chave=None):
    """Ordena selecionando o menor a cada passo. Semana 12.

    Devolve uma lista nova; a original nao muda. O(n^2) comparacoes sempre.
    """
    k = chave or _identidade
    itens = list(lista)
    n = len(itens)
    for i in range(n - 1):
        menor = i
        for j in range(i + 1, n):
            if k(itens[j]) < k(itens[menor]):
                menor = j
        if menor != i:
            itens[i], itens[menor] = itens[menor], itens[i]
    return itens


def ordenacao_por_insercao(lista, chave=None):
    """Ordena inserindo cada elemento na posicao correta. Semana 12.

    Devolve uma lista nova; a original nao muda. E estavel (iguais mantem a
    ordem de entrada) e fica perto de O(n) quando a lista ja vem quase em ordem.
    """
    k = chave or _identidade
    itens = list(lista)
    for i in range(1, len(itens)):
        atual = itens[i]
        k_atual = k(atual)
        j = i - 1
        while j >= 0 and k(itens[j]) > k_atual:
            itens[j + 1] = itens[j]
            j -= 1
        itens[j + 1] = atual
    return itens


# ---------------------------------------------------------------------------
# Parte 2 - busca de participante pelo nome (RF-05)
# ---------------------------------------------------------------------------
def preparar_busca_por_nome(participantes):
    """Ordena os participantes pela chave do nome (sem acento, minuscula).

    Devolve duas listas paralelas na mesma ordem:
      {"chaves": ["ana paula souza", ...], "registros": [{...}, ...]}
    A chave e calculada uma vez por participante, e nao a cada comparacao.
    """
    pares = [(chave_texto(p["nome"]), p) for p in participantes]
    pares = ordenacao_por_insercao(pares, chave=lambda par: par[0])
    return {"chaves": [c for c, _ in pares], "registros": [p for _, p in pares]}


def primeira_posicao(chaves, alvo):
    """Busca binaria do primeiro indice com chaves[i] >= alvo.

    Se todas forem menores, devolve len(chaves). Serve para achar o comeco
    de um bloco de nomes iguais ou de nomes com o mesmo prefixo.
    """
    inicio, fim = 0, len(chaves)
    while inicio < fim:
        meio = (inicio + fim) // 2
        if chaves[meio] < alvo:
            inicio = meio + 1
        else:
            fim = meio
    return inicio


def buscar_por_nome(por_nome, nome):
    """Participantes cujo nome normalizado e igual ao procurado.

    Devolve lista porque pode haver homonimos.
    """
    chaves = por_nome["chaves"]
    alvo = chave_texto(nome)
    i = primeira_posicao(chaves, alvo)
    achados = []
    while i < len(chaves) and chaves[i] == alvo:
        achados.append(por_nome["registros"][i])
        i += 1
    return achados


def buscar_por_prefixo(por_nome, prefixo):
    """Participantes cujo nome normalizado comeca com o prefixo ('cecilia n').

    Acha o comeco do bloco pela busca binaria e anda para frente enquanto
    o prefixo bate: O(log n + k), k = quantidade encontrada.
    """
    chaves = por_nome["chaves"]
    alvo = chave_texto(prefixo)
    if not alvo:
        return []
    i = primeira_posicao(chaves, alvo)
    achados = []
    while i < len(chaves) and chaves[i].startswith(alvo):
        achados.append(por_nome["registros"][i])
        i += 1
    return achados
