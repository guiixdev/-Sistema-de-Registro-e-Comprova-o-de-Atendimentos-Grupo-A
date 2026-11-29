# -*- coding: utf-8 -*-
"""Roteiro da medicao experimental — semanas 11 e 13 (RNF-02 e grafico de escala).

Segue o modelo do Relatorio de Comparacao Experimental de Desempenho.
Compara quatro formas de localizar um participante:
  (a) codigo, busca sequencial na lista ............ busca.busca_linear
  (b) codigo, indice hash (dicionario) ............. indice.buscar_no_indice
  (c) nome, busca linear ........................... busca.busca_linear
  (d) nome, busca binaria na lista ordenada ........ busca.busca_binaria

Tres casos por busca: melhor (primeiro elemento examinado), medio (alvos
sorteados com random.Random(SEMENTE)) e pior (ultimo elemento examinado).

Volumes: a base real (198 participantes de dados/tratados/participante.csv)
e bases AMPLIADAS de 1.000 a 100.000 registros. As ampliadas sao sinteticas,
geradas so para medir escala: o registro i copia os campos de um participante
real, com codigo P000001, P000002, ... e o nome seguido de um numero
("Lavinia Vieira Soares 199"). Nenhum dado pessoal novo e criado. Cada base
ampliada e gravada num CSV temporario (apagado no fim) para medir a carga.

Saidas em componente/medicao/resultados/:
  medicoes.csv, resultados.json, resumo.txt, grafico_escala.png,
  grafico_codigo_x_nome.png

    python componente/medicao/executar_medicao.py
"""

import csv
import datetime as dt
import json
import math
import os
import platform
import random
import re
import statistics
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "src"))

from instrumentacao import medir  # noqa: E402

import busca  # noqa: E402
import indice  # noqa: E402
from carregador import TRATADOS, carregar_csv, chave  # noqa: E402

RESULTADOS = os.path.join(AQUI, "resultados")
CSV_REAL = os.path.join(TRATADOS, "participante.csv")
AMPLIADOS = [1000, 5000, 10000, 50000, 100000]
REPETICOES = 30
AQUECIMENTO = 5
SEMENTE = 2026
LOTE_ALVO_S = 0.002    # cada repeticao dura por volta de 2 ms (ver tamanho_do_lote)
CASAS_MS = 6           # casas decimais da tabela principal (ms)

BUSCAS = [
    ("codigo_sequencial", "(a) código, busca sequencial"),
    ("codigo_indice", "(b) código, índice hash"),
    ("nome_linear", "(c) nome, busca linear"),
    ("nome_binaria", "(d) nome, busca binária"),
]
ROTULO = dict(BUSCAS)
CASOS = [("pior", "PIOR CASO"), ("medio", "CASO MEDIO"), ("melhor", "MELHOR CASO")]


# ---------------------------------------------------------------------------
# Bases
# ---------------------------------------------------------------------------
def ampliar(reais, n):
    """Base sintetica de n registros, sempre igual para o mesmo n (deterministica)."""
    base = []
    for i in range(n):
        registro = dict(reais[i % len(reais)])
        registro["id_participante"] = "P%06d" % (i + 1)
        registro["nome"] = "%s %d" % (registro["nome"], i + 1)
        base.append(registro)
    return base


def gravar_csv_base(base, caminho):
    with open(caminho, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(base[0].keys()))
        w.writeheader()
        w.writerows(base)


def ordenar_com_sorted(participantes):
    """Mesmo resultado de busca.preparar_busca_por_nome, com o sorted() do Python.

    Usado so nas bases ampliadas: a ordenacao por insercao e O(n^2) e, com
    100.000 nomes, faria da ordem de 2,5 bilhoes de deslocamentos (horas).
    """
    pares = sorted(((chave(p["nome"]), p) for p in participantes), key=lambda par: par[0])
    return {"chaves": [c for c, _ in pares], "registros": [p for _, p in pares]}


def custo(funcao, *args):
    """Mediana (ms) de um passo de preparacao, no mesmo protocolo das buscas."""
    return medir(funcao, *args, repeticoes=REPETICOES, aquecimento=AQUECIMENTO)["mediana_ms"]


def preparar_volume(caminho_csv, real):
    """Carrega a base do CSV e monta as estruturas. Mede cada passo preparatorio."""
    ordenar = busca.preparar_busca_por_nome if real else ordenar_com_sorted
    custos = {"carga_csv_ms": custo(carregar_csv, caminho_csv)}
    base = carregar_csv(caminho_csv)
    custos["ordenacao_ms"] = custo(ordenar, base)
    custos["metodo_ordenacao"] = ("busca.ordenacao_por_insercao (preparar_busca_por_nome)" if real
                                  else "sorted() do Python (insercao O(n^2) inviavel neste volume)")
    custos["dicionario_ms"] = custo(indice.indexar_por_chave, base, "id_participante")

    por_nome = ordenar(base)
    if not busca.esta_ordenada(por_nome["chaves"]):
        raise RuntimeError("lista de nomes nao ficou ordenada")
    prep = {"n": len(base),
            "codigos": [p["id_participante"] for p in base],
            # chave do nome na ordem da base, para a busca linear por nome
            "nomes": [chave(p["nome"]) for p in base],
            "indice": indice.indexar_por_chave(base, "id_participante"),
            "nomes_ordenados": por_nome["chaves"]}
    return prep, custos


# ---------------------------------------------------------------------------
# Contagem de comparacoes (separada das funcoes medidas, para nao pesar no tempo)
# ---------------------------------------------------------------------------
def contar_linear(lista, alvo):
    """Mesmo percurso de busca.busca_linear. Devolve (indice, elementos comparados)."""
    comparacoes = 0
    for i in range(len(lista)):
        comparacoes += 1
        if lista[i] == alvo:
            return i, comparacoes
    return -1, comparacoes


def contar_binaria(lista, alvo):
    """Mesmo percurso de busca.busca_binaria. Conta um elemento examinado por passo."""
    inicio, fim, comparacoes = 0, len(lista) - 1, 0
    while inicio <= fim:
        meio = (inicio + fim) // 2
        comparacoes += 1
        if lista[meio] == alvo:
            return meio, comparacoes
        if lista[meio] < alvo:
            inicio = meio + 1
        else:
            fim = meio - 1
    return -1, comparacoes


def estruturas(prep):
    """busca -> (funcao medida, estrutura, argumentos extras, funcao de contagem)."""
    return {
        "codigo_sequencial": (busca.busca_linear, prep["codigos"], (), contar_linear),
        "codigo_indice": (indice.buscar_no_indice, prep["indice"], (), None),
        "nome_linear": (busca.busca_linear, prep["nomes"], (), contar_linear),
        # a ordem foi conferida uma vez na preparacao; conferir a cada busca seria O(n)
        "nome_binaria": (busca.busca_binaria, prep["nomes_ordenados"], (False,), contar_binaria),
    }


def alvos(prep, posicoes):
    """(busca, caso) -> lista de AQUECIMENTO + REPETICOES alvos, um por chamada de medir().

    melhor: o primeiro elemento que a busca examina (na binaria, o do meio);
    pior:   o ultimo que ela examina (fim da lista; na binaria, o ultimo da
            lista ordenada, que exige o maximo de passos);
    medio:  registros das posicoes sorteadas, os mesmos nas quatro buscas.
    """
    cod, nom, ordn = prep["codigos"], prep["nomes"], prep["nomes_ordenados"]
    total = AQUECIMENTO + REPETICOES
    fixos = {"melhor": (cod[0], cod[0], nom[0], ordn[(len(ordn) - 1) // 2]),
             "pior": (cod[-1], cod[-1], nom[-1], ordn[-1])}
    saida = {}
    for caso, valores in fixos.items():
        for (b, _), alvo in zip(BUSCAS, valores):
            saida[(b, caso)] = [alvo] * total
    saida[("codigo_sequencial", "medio")] = [cod[i] for i in posicoes]
    saida[("codigo_indice", "medio")] = [cod[i] for i in posicoes]
    saida[("nome_linear", "medio")] = [nom[i] for i in posicoes]
    saida[("nome_binaria", "medio")] = [nom[i] for i in posicoes]
    return saida


# ---------------------------------------------------------------------------
# Cronometro
# ---------------------------------------------------------------------------
def tamanho_do_lote(funcao, args):
    """Quantas chamadas seguidas cabem em ~2 ms.

    Uma busca no indice leva uma fracao de microssegundo, abaixo do que o
    arredondamento de medir() (4 casas em ms) consegue mostrar. Por isso
    cada repeticao executa a busca 'lote' vezes e o tempo e dividido pelo
    lote, como faz o modulo timeit. Buscas lentas ficam com lote 1.
    """
    menor = None
    for _ in range(5):
        inicio = time.perf_counter()
        funcao(*args)
        t = time.perf_counter() - inicio
        menor = t if menor is None or t < menor else menor
    return max(1, min(100000, int(LOTE_ALVO_S / max(menor, 1e-9))))


def cronometrar(funcao, lista_args, lote):
    """medir() com um alvo por chamada: as 5 primeiras sao aquecimento, as 30 seguintes contam."""
    proximo = iter(lista_args)

    def executar_lote():
        args = next(proximo)
        for _ in range(lote):
            funcao(*args)

    r = medir(executar_lote, repeticoes=REPETICOES, aquecimento=AQUECIMENTO)
    return {k: r[k] / lote for k in ("media_ms", "mediana_ms", "minimo_ms", "maximo_ms", "desvio_ms")}


def medir_volume(prep, tipo_base, posicoes):
    """Mede as quatro buscas nos tres casos. Devolve as linhas da tabela."""
    estr = estruturas(prep)
    todos_alvos = alvos(prep, posicoes)
    linhas = []
    for b, _ in BUSCAS:
        funcao, estrutura, extra, contar = estr[b]
        # o lote de cada busca e calibrado pelo pior caso, que limita o tempo do caso medio
        lote_pior = tamanho_do_lote(funcao, (estrutura, todos_alvos[(b, "pior")][0]) + extra)
        for caso, _ in CASOS:
            lista_alvos = todos_alvos[(b, caso)]
            lista_args = [(estrutura, a) + extra for a in lista_alvos]
            medidos = lista_alvos[AQUECIMENTO:]
            comparacoes = []
            for a in medidos:
                achou = funcao(estrutura, a, *extra)
                if achou == -1 or achou == []:
                    raise RuntimeError("%s nao achou %r: medicao invalida" % (b, a))
                if contar is None:
                    comparacoes.append(1)        # um acesso ao dicionario
                else:
                    pos, n_comp = contar(estrutura, a)
                    if pos != achou:
                        raise RuntimeError("contagem de %s diverge da busca medida" % b)
                    comparacoes.append(n_comp)
            lote = lote_pior if caso == "medio" else tamanho_do_lote(funcao, lista_args[0])
            r = cronometrar(funcao, lista_args, lote)
            linhas.append(dict(volume=prep["n"], base=tipo_base, algoritmo=b, caso=caso,
                               semente=SEMENTE if caso == "medio" else "",
                               repeticoes=REPETICOES, aquecimento=AQUECIMENTO, lote=lote,
                               comparacoes_mediana=_inteiro(statistics.median(comparacoes)),
                               alvo=("%d sorteados" % REPETICOES if caso == "medio"
                                    else (lista_alvos[0] if b.startswith("codigo") else "nome (omitido: dado pessoal)")),
                               **r))
    return linhas


def _inteiro(valor):
    return int(valor) if valor == int(valor) else valor


def sortear_posicoes(n):
    """Posicoes do caso medio: random.Random(SEMENTE) novo a cada volume, sem reposicao."""
    return random.Random(SEMENTE).sample(range(n), AQUECIMENTO + REPETICOES)


def medir_base_real():
    """Atalho usado pelo menu (main.py, opcao 5): so a base real."""
    prep, _ = preparar_volume(CSV_REAL, real=True)
    return medir_volume(prep, "real", sortear_posicoes(prep["n"]))


# ---------------------------------------------------------------------------
# Ambiente
# ---------------------------------------------------------------------------
def _comando(args):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def energia():
    saida = _comando(["pmset", "-g", "batt"])
    fonte = re.search(r"Now drawing from '([^']+)'", saida)
    carga = re.search(r"(\d+)%;\s*([\w ]+?);", saida)
    if not fonte:
        return "nao identificada"
    nome = {"Battery Power": "bateria", "AC Power": "tomada (AC)"}.get(fonte.group(1), fonte.group(1))
    if carga:
        return "%s (pmset: '%s', carga %s%%, %s)" % (nome, fonte.group(1), carga.group(1), carga.group(2))
    return "%s (pmset: '%s')" % (nome, fonte.group(1))


def _energia_inicio_fim(inicio, fim):
    if inicio is None or inicio.split(" (")[0] == fim.split(" (")[0]:
        return fim
    return "mudou durante a medicao: inicio %s; fim %s" % (inicio, fim)


def ambiente(energia_inicio=None):
    cpu = _comando(["sysctl", "-n", "machdep.cpu.brand_string"]) or platform.processor() or platform.machine()
    memoria = _comando(["sysctl", "-n", "hw.memsize"])
    memoria = "%d GB" % (int(memoria) // 1024 ** 3) if memoria.isdigit() else "nao informada"
    return {"processador": cpu, "memoria": memoria,
            "sistema": "%s %s (%s)" % (platform.system(), platform.mac_ver()[0] or platform.release(),
                                       platform.machine()),
            "python": "%s %s" % (platform.python_implementation(), platform.python_version()),
            "uso_exclusivo": "nao (outros programas abertos durante a medicao)",
            "energia": _energia_inicio_fim(energia_inicio, energia()),
            "data": dt.datetime.now().strftime("%d/%m/%Y %H:%M")}


# ---------------------------------------------------------------------------
# Saidas
# ---------------------------------------------------------------------------
CAMPOS_CSV = ["volume", "base", "algoritmo", "caso", "semente", "repeticoes", "aquecimento", "lote",
              "mediana_ms", "minimo_ms", "maximo_ms", "media_ms", "desvio_ms", "comparacoes_mediana", "alvo"]


def gravar_csv(linhas, caminho):
    with open(caminho, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=CAMPOS_CSV)
        w.writeheader()
        for l in linhas:
            w.writerow({k: ("%.8f" % l[k] if k.endswith("_ms") else l[k]) for k in CAMPOS_CSV})


def gravar_json(linhas, custos, posicoes, info, caminho):
    dados = {
        "ambiente": info,
        "protocolo": {"repeticoes": REPETICOES, "aquecimento_descartado": AQUECIMENTO,
                      "semente": SEMENTE, "gerador": "random.Random(semente), novo a cada volume",
                      "lote_alvo_ms": LOTE_ALVO_S * 1000,
                      "unidade_tempo": "ms por busca",
                      "comparacoes": "elementos examinados (linear e binaria); 1 acesso no indice hash",
                      "casos": {"melhor": "primeiro elemento examinado pela busca",
                                "medio": "%d alvos sorteados (%d de aquecimento + %d medidos), um por repeticao"
                                         % (AQUECIMENTO + REPETICOES, AQUECIMENTO, REPETICOES),
                                "pior": "ultimo elemento examinado (fim da lista; na binaria, ultimo da lista ordenada)"},
                      "bases_ampliadas": "sinteticas: codigo P000001.., nome real + numero, demais campos copiados"},
        "volumes": sorted(custos),
        "algoritmos": [{"chave": b, "rotulo": r} for b, r in BUSCAS],
        "linhas": [{"algoritmo": l["algoritmo"], "volume": l["volume"], "base": l["base"], "caso": l["caso"],
                    "mediana_ms": round(l["mediana_ms"], 8), "minimo_ms": round(l["minimo_ms"], 8),
                    "maximo_ms": round(l["maximo_ms"], 8), "media_ms": round(l["media_ms"], 8),
                    "desvio_ms": round(l["desvio_ms"], 8), "comparacoes_mediana": l["comparacoes_mediana"],
                    "lote": l["lote"], "alvo": l["alvo"], "semente": l["semente"] or None}
                   for l in linhas],
        "custos_preparatorios": [dict(volume=n, **{k: (round(v, 4) if isinstance(v, float) else v)
                                                   for k, v in c.items()})
                                 for n, c in sorted(custos.items())],
        "posicoes_sorteadas_caso_medio": {str(n): p for n, p in sorted(posicoes.items())},
    }
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)


def numero(valor, casas=2):
    """1234.5 -> '1.234,50' (padrao brasileiro)."""
    texto = "{:,.{c}f}".format(valor, c=casas)
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def comp(valor):
    return numero(valor, 0) if valor == int(valor) else numero(valor, 1)


def linha_de(linhas, volume, algoritmo, caso):
    for l in linhas:
        if l["volume"] == volume and l["algoritmo"] == algoritmo and l["caso"] == caso:
            return l
    raise KeyError((volume, algoritmo, caso))


def mediana(linhas, volume, algoritmo, caso="pior"):
    return linha_de(linhas, volume, algoritmo, caso)["mediana_ms"]


def tabela(linhas, caso):
    volumes = sorted({l["volume"] for l in linhas})
    cab = "%-30s | %7s | %12s | %12s | %12s | %12s" % (
        "algoritmo", "n", "mediana (ms)", "minimo (ms)", "maximo (ms)", "comparacoes")
    saida = [cab, "-" * len(cab)]
    for b, rotulo in BUSCAS:
        for n in volumes:
            l = linha_de(linhas, n, b, caso)
            saida.append("%-30s | %7s | %12s | %12s | %12s | %12s" % (
                rotulo.replace("ó", "o").replace("í", "i").replace("á", "a"), numero(n, 0),
                numero(l["mediana_ms"], CASAS_MS), numero(l["minimo_ms"], CASAS_MS),
                numero(l["maximo_ms"], CASAS_MS),
                "1 acesso" if b == "codigo_indice" else comp(l["comparacoes_mediana"])))
    return saida


def escrever_resumo(linhas, custos, info, caminho):
    n_real, n_max = min(custos), max(custos)
    texto = [
        "RELATORIO DE MEDICAO - BUSCA DE PARTICIPANTE (RNF-02, RF-04, RF-05)",
        "Gerado por componente/medicao/executar_medicao.py em %s" % info["data"],
        "",
        "AMBIENTE",
        "  Processador: %s | Memoria: %s" % (info["processador"], info["memoria"]),
        "  Sistema: %s | %s" % (info["sistema"], info["python"]),
        "  Uso exclusivo da maquina: %s" % info["uso_exclusivo"],
        "  Fonte de energia: %s" % info["energia"],
        "",
        "METODO",
        "  Algoritmos: (a) codigo, busca sequencial na lista (busca.busca_linear);",
        "              (b) codigo, indice hash (indice.buscar_no_indice, dicionario Python);",
        "              (c) nome, busca linear na lista (busca.busca_linear);",
        "              (d) nome, busca binaria na lista ordenada (busca.busca_binaria).",
        "  Nomes comparados pela chave normalizada (sem acento, minuscula), calculada antes.",
        "  Volumes: n = %d e a base real (dados/tratados/participante.csv). Os volumes de" % n_real,
        "  1.000 a 100.000 sao AMPLIACOES SINTETICAS para medir escala: codigo P000001..,",
        "  nome = nome de um participante real + numero, demais campos copiados. Nenhum dado",
        "  pessoal novo; cada base ampliada vai para um CSV temporario, apagado no fim.",
        "  Casos: melhor = primeiro elemento examinado (na binaria, o elemento do meio);",
        "         medio  = alvos sorteados com random.Random(%d), gerador novo a cada volume:" % SEMENTE,
        "                  %d posicoes sem reposicao, um alvo por repeticao (%d de aquecimento" % (
            AQUECIMENTO + REPETICOES, AQUECIMENTO),
        "                  + %d medidos), os mesmos registros nas quatro buscas;" % REPETICOES,
        "         pior   = ultimo elemento examinado (fim da lista; na binaria, ultimo da lista",
        "                  ordenada, que exige o maximo de passos).",
        "  Repeticoes: instrumentacao.medir(..., repeticoes=%d, aquecimento=%d); as %d primeiras" % (
            REPETICOES, AQUECIMENTO, AQUECIMENTO),
        "  execucoes sao descartadas. Buscas muito rapidas rodam em lote dentro de cada repeticao",
        "  (lote escolhido para ~2 ms) e o tempo e dividido pelo lote; o lote esta no medicoes.csv.",
        "  medir() arredonda cada repeticao a 0,0001 ms; dividido pelo lote, a resolucao fica",
        "  0,0001/lote ms. Com lote 1 ou 2 (buscas lineares nos maiores volumes, ver coluna lote)",
        "  as ultimas casas dos valores saem zeradas.",
        "  Comparacoes: elementos examinados (mediana dos %d alvos medidos), contados por funcoes" % REPETICOES,
        "  separadas das medidas; no indice hash conta-se 1 acesso ao dicionario.",
        "  A ordem da lista da binaria e conferida uma vez na preparacao, nao a cada busca.",
        "  Tempos em milissegundos por busca, %d casas decimais em toda a tabela." % CASAS_MS,
    ]
    for caso, titulo in CASOS:
        texto += ["", "%s - tempo por busca (ms), %d repeticoes" % (titulo, REPETICOES)]
        texto += ["  " + t for t in tabela(linhas, caso)]
    texto += ["", "CUSTOS PREPARATORIOS - feitos uma vez por carga (mediana de %d execucoes, ms)" % REPETICOES,
              "  %9s | %12s | %13s | %12s | %s" % ("n", "carga CSV", "ordenacao", "dicionario",
                                                   "metodo de ordenacao")]
    for n, c in sorted(custos.items()):
        texto.append("  %9s | %12s | %13s | %12s | %s" % (
            numero(n, 0), numero(c["carga_csv_ms"], 3), numero(c["ordenacao_ms"], 3),
            numero(c["dicionario_ms"], 3), c["metodo_ordenacao"]))
    texto += ["  carga CSV = carregador.carregar_csv do arquivo para lista de dicionarios;",
              "  ordenacao = chave do nome + ordenacao (estrutura da busca binaria);",
              "  dicionario = indice.indexar_por_chave(base, 'id_participante')."]

    a0, b0, c0, d0 = (mediana(linhas, n_real, b) for b, _ in BUSCAS)
    a1, b1, c1, d1 = (mediana(linhas, n_max, b) for b, _ in BUSCAS)
    texto += [
        "",
        "COMPARACOES (pior caso, mediana, ms)",
        "  n = %s: codigo sequencial %s x indice %s (%sx); nome linear %s x binaria %s (%sx)"
        % (numero(n_real, 0), numero(a0, CASAS_MS), numero(b0, CASAS_MS), numero(a0 / b0, 1),
           numero(c0, CASAS_MS), numero(d0, CASAS_MS), numero(c0 / d0, 1)),
        "  n = %s: codigo sequencial %s x indice %s (%sx); nome linear %s x binaria %s (%sx)"
        % (numero(n_max, 0), numero(a1, CASAS_MS), numero(b1, CASAS_MS), numero(a1 / b1, 0),
           numero(c1, CASAS_MS), numero(d1, CASAS_MS), numero(c1 / d1, 0)),
        "  Buscas do componente, codigo (indice) x nome (binaria): %s x %s ms em n = %s;"
        % (numero(b0, CASAS_MS), numero(d0, CASAS_MS), numero(n_real, 0)),
        "  %s x %s ms em n = %s." % (numero(b1, CASAS_MS), numero(d1, CASAS_MS), numero(n_max, 0)),
        "",
        "CONCLUSAO",
    ]
    texto += ["  " + l for l in conclusao(linhas, n_real, n_max)]
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write("\n".join(texto) + "\n")
    return "\n".join(texto)


def conclusao(linhas, n_real, n_max):
    a0, b0, c0, d0 = (mediana(linhas, n_real, b) for b, _ in BUSCAS)
    a1, b1, c1, d1 = (mediana(linhas, n_max, b) for b, _ in BUSCAS)
    cd0 = linha_de(linhas, n_real, "nome_binaria", "pior")["comparacoes_mediana"]
    cd1 = linha_de(linhas, n_max, "nome_binaria", "pior")["comparacoes_mediana"]
    return [
        "No pior caso, a busca por codigo no indice ficou praticamente constante (%s ms com"
        % numero(b0, CASAS_MS),
        "%s registros e %s ms com %s), enquanto a sequencial cresceu %sx para uma base"
        % (numero(n_real, 0), numero(b1, CASAS_MS), numero(n_max, 0), numero(a1 / a0, 0)),
        "%sx maior; com %s registros o indice respondeu %sx mais rapido, o que atende o RNF-02."
        % (numero(n_max / n_real, 0), numero(n_max, 0), numero(a1 / b1, 0)),
        "Por nome, a binaria passou de %s para %s comparacoes e de %s para %s ms, contra"
        % (comp(cd0), comp(cd1), numero(d0, CASAS_MS), numero(d1, CASAS_MS)),
        "%s e %s ms da linear." % (numero(c0, CASAS_MS), numero(c1, CASAS_MS)),
        "Na base real de %s participantes a busca mais lenta levou %s ms, imperceptivel para"
        % (numero(n_real, 0), numero(max(a0, b0, c0, d0), CASAS_MS)),
        "quem usa; a diferenca entre as estruturas so pesa quando a base cresce.",
    ]


# ---------------------------------------------------------------------------
# Graficos (matplotlib; legiveis impressos em preto e branco)
# ---------------------------------------------------------------------------
# cor + marcador + tipo de linha + hachura: a identidade nao depende so da cor
ESTILO = {
    "codigo_sequencial": {"cor": "#2a78d6", "marcador": "o", "linha": "-", "hachura": ""},
    "codigo_indice": {"cor": "#eb6834", "marcador": "s", "linha": "--", "hachura": "///"},
    "nome_linear": {"cor": "#1baf7a", "marcador": "^", "linha": "-.", "hachura": "..."},
    "nome_binaria": {"cor": "#eda100", "marcador": "D", "linha": ":", "hachura": "xxx"},
}
TINTA = "#0b0b0b"
TINTA_2 = "#52514e"
GRADE = "#d9d8d4"


def ms_curto(v):
    """Rotulo de barra: casas suficientes para o valor aparecer."""
    return numero(v, 3 if v >= 1 else 4 if v >= 0.01 else 6)


def _eixo_log(eixo, ticker):
    def rotulo(v, _pos):
        if v >= 1:
            return numero(v, 0)
        return numero(v, len(("%.10f" % v).rstrip("0").split(".")[1]))
    eixo.set_major_formatter(ticker.FuncFormatter(rotulo))


def _estilo_base(ax):
    ax.set_facecolor("white")
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(TINTA_2)
    ax.tick_params(colors=TINTA_2, labelsize=10)
    ax.grid(True, which="major", color=GRADE, linewidth=0.8)
    ax.set_axisbelow(True)


def grafico_escala(linhas, caminho):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import ticker

    volumes = sorted({l["volume"] for l in linhas})
    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=150)
    _estilo_base(ax)
    finais = []
    for b, rotulo in BUSCAS:
        e = ESTILO[b]
        y = [mediana(linhas, n, b) for n in volumes]
        ax.plot(volumes, y, color=e["cor"], linestyle=e["linha"], linewidth=2,
                marker=e["marcador"], markersize=8, markeredgecolor=TINTA, markeredgewidth=0.8,
                label=rotulo)
        finais.append([math.log10(y[-1]), rotulo.split(") ")[1]])
    # rotulo no fim de cada curva; curvas muito proximas tem o rotulo afastado
    finais.sort()
    for i in range(1, len(finais)):
        finais[i][0] = max(finais[i][0], finais[i - 1][0] + 0.14)
    for pos, texto in finais:
        ax.annotate(texto, xy=(volumes[-1] * 1.12, 10 ** pos), va="center", fontsize=10, color=TINTA)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(volumes[0] * 0.7, volumes[-1] * 6)
    ax.set_xticks(volumes)
    _eixo_log(ax.xaxis, ticker)
    _eixo_log(ax.yaxis, ticker)
    ax.xaxis.set_minor_formatter(ticker.NullFormatter())
    ax.set_xlabel("Registros na base (escala logarítmica)", fontsize=11, color=TINTA)
    ax.set_ylabel("Tempo por busca, em milissegundos (escala logarítmica)", fontsize=11, color=TINTA)
    fig.suptitle("Tempo de busca de participante conforme a base cresce", fontsize=14,
                 color=TINTA, x=0.07, ha="left", y=0.97)
    ax.set_title("Pior caso de cada busca, mediana de %d repetições. n = %d é a base real; "
                 "de 1.000 a 100.000, ampliações sintéticas." % (REPETICOES, volumes[0]),
                 fontsize=10, color=TINTA_2, loc="left")
    ax.legend(loc="upper left", fontsize=10, frameon=True, framealpha=1, edgecolor=GRADE)
    fig.tight_layout()
    fig.savefig(caminho, facecolor="white")
    plt.close(fig)


def grafico_codigo_x_nome(linhas, caminho):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import ticker

    n_real, n_max = min(l["volume"] for l in linhas), max(l["volume"] for l in linhas)
    grupos = [n_real, n_max]
    largura = 0.19
    fig, ax = plt.subplots(figsize=(10, 6.2), dpi=150)
    _estilo_base(ax)
    ax.grid(False, axis="x")
    for i, (b, rotulo) in enumerate(BUSCAS):
        e = ESTILO[b]
        xs = [g + (i - 1.5) * (largura + 0.02) for g in range(len(grupos))]
        ys = [mediana(linhas, n, b) for n in grupos]
        barras = ax.bar(xs, ys, width=largura, color=e["cor"], hatch=e["hachura"],
                        edgecolor=TINTA, linewidth=0.8, label=rotulo)
        for barra, y in zip(barras, ys):
            ax.annotate("%s ms" % ms_curto(y), xy=(barra.get_x() + barra.get_width() / 2, y),
                        xytext=(0, 4), textcoords="offset points", ha="center", va="bottom",
                        fontsize=8.5, color=TINTA)
    ax.set_yscale("log")
    _eixo_log(ax.yaxis, ticker)
    pior = [l["mediana_ms"] for l in linhas if l["caso"] == "pior"]
    ax.set_ylim(top=max(pior) * 6)
    ax.set_xticks(range(len(grupos)))
    ax.set_xticklabels(["n = %s (base real)" % numero(n_real, 0),
                        "n = %s (ampliação sintética)" % numero(n_max, 0)], fontsize=11, color=TINTA)
    ax.set_ylabel("Tempo por busca, em milissegundos (escala logarítmica)", fontsize=11, color=TINTA)
    b0, d0 = mediana(linhas, n_real, "codigo_indice"), mediana(linhas, n_real, "nome_binaria")
    b1, d1 = mediana(linhas, n_max, "codigo_indice"), mediana(linhas, n_max, "nome_binaria")
    fig.suptitle("Busca por código x busca por nome", fontsize=14, color=TINTA, x=0.07, ha="left", y=0.985)
    ax.set_title("Pior caso, mediana de %d repetições. "
                 "Buscas do componente: código no índice x nome na binária\n"
                 "n = %s: %s ms x %s ms  |  n = %s: %s ms x %s ms"
                 % (REPETICOES, numero(n_real, 0), ms_curto(b0), ms_curto(d0),
                    numero(n_max, 0), ms_curto(b1), ms_curto(d1)),
                 fontsize=10, color=TINTA_2, loc="left")
    ax.legend(loc="upper left", fontsize=10, frameon=True, framealpha=1, edgecolor=GRADE, ncol=2)
    fig.tight_layout()
    fig.savefig(caminho, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------------------
def main():
    os.makedirs(RESULTADOS, exist_ok=True)
    reais = carregar_csv(CSV_REAL)
    linhas, custos, posicoes = [], {}, {}
    energia_inicio = energia()

    volumes = [(len(reais), CSV_REAL, True)]
    with tempfile.TemporaryDirectory() as pasta:
        for n in AMPLIADOS:
            caminho = os.path.join(pasta, "ampliada_%d.csv" % n)
            gravar_csv_base(ampliar(reais, n), caminho)
            volumes.append((n, caminho, False))
        for n, caminho, real in volumes:
            print("Medindo %s (n = %d)..." % ("base real" if real else "base ampliada", n))
            prep, custos[n] = preparar_volume(caminho, real)
            posicoes[n] = sortear_posicoes(n)
            linhas += medir_volume(prep, "real" if real else "ampliada", posicoes[n])

    info = ambiente(energia_inicio)
    gravar_csv(linhas, os.path.join(RESULTADOS, "medicoes.csv"))
    gravar_json(linhas, custos, posicoes, info, os.path.join(RESULTADOS, "resultados.json"))
    texto = escrever_resumo(linhas, custos, info, os.path.join(RESULTADOS, "resumo.txt"))
    try:
        grafico_escala(linhas, os.path.join(RESULTADOS, "grafico_escala.png"))
        grafico_codigo_x_nome(linhas, os.path.join(RESULTADOS, "grafico_codigo_x_nome.png"))
    except ImportError:
        print("matplotlib nao instalado: graficos nao gerados (pip install -r requirements.txt)")
    print()
    print(texto)
    print()
    print("Arquivos gravados em %s" % RESULTADOS)


if __name__ == "__main__":
    main()
