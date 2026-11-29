from componente.src.fila_atendimento import FilaAtendimento

def test_prioritarios_sao_atendidos_antes_dos_comuns():
    f = FilaAtendimento(lambda x: x["prioridade"])
    f.adicionar({"id": 1, "prioridade": False})
    f.adicionar({"id": 2, "prioridade": True})
    assert f.proximo()["id"] == 2
    assert f.proximo()["id"] == 1
    assert f.proximo() is None

def test_fila_vazia():
    f = FilaAtendimento()
    assert f.vazia()
    assert len(f) == 0
