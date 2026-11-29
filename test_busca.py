from componente.src.busca import ordenar_por_nome, busca_binaria_por_nome

def test_busca_binaria_encontra_nome():
    itens = ordenar_por_nome([{"nome": "Carlos"}, {"nome": "Ana"}, {"nome": "Bruna"}])
    assert busca_binaria_por_nome(itens, "ana")["nome"] == "Ana"

def test_busca_binaria_nao_encontra():
    itens = ordenar_por_nome([{"nome": "Carlos"}, {"nome": "Ana"}])
    assert busca_binaria_por_nome(itens, "Zeca") is None

def test_primeiro_nome_duplicado():
    itens = ordenar_por_nome([{"nome": "Ana", "id": 1}, {"nome": "Ana", "id": 2}])
    assert busca_binaria_por_nome(itens, "Ana")["id"] == 1
