"""Índice em memória para localizar participantes por código."""
class IndiceParticipantes:
    def __init__(self):
        self._por_codigo = {}

    def adicionar(self, codigo: str, participante):
        codigo = self._validar_codigo(codigo)
        if codigo in self._por_codigo:
            raise ValueError(f"Já existe participante com código {codigo}.")
        self._por_codigo[codigo] = participante

    def atualizar(self, codigo: str, participante):
        codigo = self._validar_codigo(codigo)
        if codigo not in self._por_codigo:
            raise KeyError(codigo)
        self._por_codigo[codigo] = participante

    def buscar(self, codigo: str):
        return self._por_codigo.get(self._validar_codigo(codigo))

    def remover(self, codigo: str) -> bool:
        return self._por_codigo.pop(self._validar_codigo(codigo), None) is not None

    def __len__(self):
        return len(self._por_codigo)

    @staticmethod
    def _validar_codigo(codigo):
        if not isinstance(codigo, str) or not codigo.strip():
            raise ValueError("Código deve ser texto não vazio.")
        return codigo.strip().upper()
