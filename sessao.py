"""Registro de sessões com histórico de desfazer/refazer baseado em duas pilhas."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

@dataclass(frozen=True)
class RegistroPresenca:
    participante_id: str
    oficina_id: str
    data: str
    situacao: str
    profissional_id: Optional[str] = None
    registrado_em: Optional[str] = None

    def __post_init__(self):
        if not self.participante_id.strip() or not self.oficina_id.strip():
            raise ValueError("Participante e oficina são obrigatórios.")
        if self.situacao not in {"PRESENTE", "FALTA", "JUSTIFICADA"}:
            raise ValueError("Situação deve ser PRESENTE, FALTA ou JUSTIFICADA.")

class SessaoPresenca:
    """Mantém registros e histórico; cada alteração é uma ação reversível."""
    def __init__(self):
        self.registros: list[RegistroPresenca] = []
        self._desfazer: list[tuple[str, RegistroPresenca]] = []
        self._refazer: list[tuple[str, RegistroPresenca]] = []

    def registrar(self, registro: RegistroPresenca) -> None:
        self.registros.append(registro)
        self._desfazer.append(("remover", registro))
        self._refazer.clear()

    def desfazer(self) -> bool:
        if not self._desfazer:
            return False
        acao, registro = self._desfazer.pop()
        if acao == "remover":
            # Remove a última ocorrência igual, preservando registros anteriores.
            for i in range(len(self.registros) - 1, -1, -1):
                if self.registros[i] == registro:
                    self.registros.pop(i)
                    break
            self._refazer.append(("adicionar", registro))
        return True

    def refazer(self) -> bool:
        if not self._refazer:
            return False
        acao, registro = self._refazer.pop()
        if acao == "adicionar":
            self.registros.append(registro)
            self._desfazer.append(("remover", registro))
        return True

    def listar(self) -> list[RegistroPresenca]:
        return list(self.registros)
