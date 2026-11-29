"""Demonstração local das estruturas de dados do SIRCA (sem dados reais)."""
from sessao import RegistroPresenca, SessaoPresenca
from fila_atendimento import FilaAtendimento
from indice import IndiceParticipantes
from busca import ordenar_por_nome, busca_binaria_por_nome

def main():
    sessao = SessaoPresenca()
    sessao.registrar(RegistroPresenca("P001", "OF01", "2026-03-10", "PRESENTE"))
    print("Registros:", len(sessao.listar()))
    sessao.desfazer()
    print("Após desfazer:", len(sessao.listar()))
    sessao.refazer()
    print("Após refazer:", len(sessao.listar()))

    fila = FilaAtendimento(lambda item: item.get("prioridade", False))
    fila.adicionar({"nome": "Atendimento comum", "prioridade": False})
    fila.adicionar({"nome": "Atendimento prioritário", "prioridade": True})
    print("Próximo:", fila.proximo()["nome"])

    indice = IndiceParticipantes()
    indice.adicionar("P001", {"codigo": "P001", "nome": "Ana Souza"})
    print("Busca por código:", indice.buscar("P001"))

    pessoas = ordenar_por_nome([
        {"codigo": "P002", "nome": "Carlos Lima"},
        {"codigo": "P001", "nome": "Ana Souza"},
    ])
    print("Busca binária:", busca_binaria_por_nome(pessoas, "Ana Souza"))

if __name__ == "__main__":
    main()
