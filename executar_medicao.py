"""Medição reproduzível com dados sintéticos; não usa a base do Instituto."""
from time import perf_counter
from random import Random
import csv
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from indice import IndiceParticipantes
from busca import ordenar_por_nome, busca_binaria_por_nome

def medir(n, repeticoes=200):
    rng = Random(2026 + n)
    codigos = [f"P{i:06d}" for i in range(n)]
    alvo = codigos[-1]
    dicionario = {c: {"codigo": c, "nome": f"Pessoa {c}"} for c in codigos}
    lista = [{"codigo": c, "nome": f"Pessoa {c}"} for c in codigos]
    lista_nome = ordenar_por_nome(lista)
    # Busca sequencial por código
    t0 = perf_counter()
    for _ in range(repeticoes):
        next((x for x in lista if x["codigo"] == alvo), None)
    sequencial = (perf_counter() - t0) / repeticoes
    # Índice hash/dicionário
    t0 = perf_counter()
    for _ in range(repeticoes):
        dicionario.get(alvo)
    indice = (perf_counter() - t0) / repeticoes
    # Busca binária por nome
    nome_alvo = f"Pessoa {alvo}"
    t0 = perf_counter()
    for _ in range(repeticoes):
        busca_binaria_por_nome(lista_nome, nome_alvo)
    binaria = (perf_counter() - t0) / repeticoes
    return {"registros": n, "sequencial_us": sequencial * 1e6,
            "indice_us": indice * 1e6, "binaria_us": binaria * 1e6}

def main():
    saida = Path(__file__).resolve().parent / "resultados_medicao.csv"
    tamanhos = [100, 1000, 5000, 10000]
    resultados = [medir(n) for n in tamanhos]
    with saida.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=resultados[0].keys())
        w.writeheader()
        w.writerows(resultados)
    print(f"Resultados gravados em: {saida}")
    for r in resultados:
        print(r)

if __name__ == "__main__":
    main()
