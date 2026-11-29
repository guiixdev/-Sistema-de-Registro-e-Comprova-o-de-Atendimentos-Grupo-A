# -*- coding: utf-8 -*-
"""Estruturas de dados do componente.

Regra da disciplina: cada estrutura e primeiro USADA, depois MODIFICADA e so
entao IMPLEMENTADA. Os esqueletos abaixo seguem essa ordem.

As duas classes guardam os itens numa lista Python. Sao as unicas classes do
componente: o resto e feito com funcoes, listas e dicionarios.
"""


class Pilha:
    """Ultimo a entrar, primeiro a sair. Usada para desfazer a ultima operacao."""

    def __init__(self):
        self._itens = []

    def empilhar(self, item):
        # o topo e o fim da lista: append e pop no fim custam O(1)
        self._itens.append(item)

    def desempilhar(self):
        if self.vazia():
            raise IndexError("pilha vazia: nao ha item para desempilhar")
        return self._itens.pop()

    def topo(self):
        """Mostra o item do topo sem retirar."""
        if self.vazia():
            raise IndexError("pilha vazia: nao ha item no topo")
        return self._itens[-1]

    def como_lista(self):
        """Copia dos itens, da base para o topo (so para exibir)."""
        return list(self._itens)

    def vazia(self):
        return len(self._itens) == 0

    def __len__(self):
        return len(self._itens)


class Fila:
    """Primeiro a entrar, primeiro a sair. Usada para atendimento em ordem."""

    def __init__(self):
        self._itens = []

    def enfileirar(self, item):
        self._itens.append(item)

    def desenfileirar(self):
        if self.vazia():
            raise IndexError("fila vazia: nao ha ninguem para chamar")
        # pop(0) desloca os demais itens (O(n)); para a fila de uma
        # assistente social, com dezenas de pessoas por dia, nao pesa
        return self._itens.pop(0)

    def primeiro(self):
        """Mostra quem esta na frente sem retirar."""
        if self.vazia():
            raise IndexError("fila vazia: nao ha ninguem na frente")
        return self._itens[0]

    def como_lista(self):
        """Copia dos itens, do primeiro ao ultimo (so para exibir)."""
        return list(self._itens)

    def vazia(self):
        return len(self._itens) == 0

    def __len__(self):
        return len(self._itens)
