"""Busca binária por nome em coleção previamente ordenada."""
from collections.abc import Sequence
from typing import Any, Callable

def busca_binaria_por_nome(itens: Sequence[Any], nome: str,
                           chave: Callable[[Any], str] = lambda x: x["nome"]):
    """Retorna o primeiro item cujo nome normalizado corresponde ao procurado.

    Pré-condição: itens devem estar ordenados pela mesma chave normalizada.
    """
    alvo = _normalizar(nome)
    inicio, fim = 0, len(itens) - 1
    encontrado = None
    while inicio <= fim:
        meio = (inicio + fim) // 2
        atual = _normalizar(chave(itens[meio]))
        if atual < alvo:
            inicio = meio + 1
        elif atual > alvo:
            fim = meio - 1
        else:
            encontrado = meio
            fim = meio - 1  # garante a primeira ocorrência em caso de nomes repetidos
    return None if encontrado is None else itens[encontrado]

def ordenar_por_nome(itens, chave=lambda x: x["nome"]):
    return sorted(itens, key=lambda item: _normalizar(chave(item)))

def _normalizar(valor: str) -> str:
    return " ".join(str(valor).strip().casefold().split())
