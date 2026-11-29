# -*- coding: utf-8 -*-
"""Indice de registros por chave.

Comparar a busca em lista com a busca por chave e o experimento central da
semana 10. Nao apague a versao lenta: ela e a base da comparacao.
"""


def indexar_por_chave(registros, campo_chave):
    """Devolve um dicionario chave -> lista de registros. Semana 10.

    O dicionario do Python e uma tabela hash: depois de montado, achar uma
    chave custa em media O(1), sem percorrer os registros. A montagem passa
    uma vez por todos (O(n)) e e feita so na carga.
    """
    indice = {}
    for registro in registros:
        valor = registro.get(campo_chave)
        if valor not in indice:
            indice[valor] = []
        indice[valor].append(registro)
    return indice


def buscar_em_lista(registros, campo, valor):
    """Busca percorrendo item a item. Mantida de proposito para comparacao."""
    return [r for r in registros if r.get(campo) == valor]


def buscar_no_indice(indice, valor):
    """Busca usando o indice construido. Semana 10.

    Devolve a lista de registros com aquela chave (vazia se nao houver),
    no mesmo formato de buscar_em_lista.
    """
    return indice.get(valor, [])
