"""Filas separadas de atendimento prioritário e comum.

A regra de classificação é fornecida pelo chamador, pois a RN-06 do projeto
deve ser aplicada conforme o documento oficial da equipe.
"""
from collections import deque
from typing import Callable, Any

class FilaAtendimento:
    def __init__(self, classificador_prioridade: Callable[[Any], bool] | None = None):
        self.prioritarios = deque()
        self.comuns = deque()
        self.classificador_prioridade = classificador_prioridade or (lambda item: False)

    def adicionar(self, atendimento: Any) -> str:
        if self.classificador_prioridade(atendimento):
            self.prioritarios.append(atendimento)
            return "prioritario"
        self.comuns.append(atendimento)
        return "comum"

    def proximo(self):
        if self.prioritarios:
            return self.prioritarios.popleft()
        if self.comuns:
            return self.comuns.popleft()
        return None

    def __len__(self):
        return len(self.prioritarios) + len(self.comuns)

    def vazia(self) -> bool:
        return len(self) == 0
