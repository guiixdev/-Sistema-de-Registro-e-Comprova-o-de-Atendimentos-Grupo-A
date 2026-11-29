# -*- coding: utf-8 -*-
"""Indicadores de qualidade da informacao, antes e depois do tratamento.

Execute depois de tratamento.py:
    python componente/src/qualidade.py

Le os arquivos brutos e os tratados e grava dados/tratados/indicadores_qualidade.json,
usado no Relatorio de Qualidade da Informacao (E3.3). Cada indicador diz o que
foi contado e sobre qual total, para que a medicao possa ser repetida.
"""

import collections
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import carregador as cg  # noqa: E402
import tratamento as tr  # noqa: E402

ISO = re.compile(r"\d{4}-\d{2}-\d{2}$")


def pct(parte, total):
    return round(100.0 * parte / total, 1) if total else 0.0


def ler_tratado(nome):
    with open(os.path.join(cg.TRATADOS, nome), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    import openpyxl
    livro = openpyxl.load_workbook(tr.PLANILHA, data_only=True)

    def aba(nome):
        return [l for _, l in tr.ler_aba(livro, nome)[1] if not tr.vazia(l)]

    freq = [l for l in aba("Frequencia") if not tr.eh_recado(l)]
    part = aba("Participantes")
    fam = [l for l in aba("CadastroFamilias") if not tr.eh_recado(l)]
    enc = aba("Encaminhamentos")
    doa = aba("Doacoes")
    oficinas = {cg.normalizar_codigo(l[0], "OF") for l in aba("Oficinas")}
    codigos_part = {cg.normalizar_codigo(l[0], "P") for l in part if cg.normalizar_codigo(l[0], "P")}

    t_freq = ler_tratado("frequencia.csv")
    t_part = ler_tratado("participante.csv")
    t_fam = ler_tratado("familia.csv")
    t_enc = ler_tratado("encaminhamento.csv")
    rej = ler_tratado("rejeicoes.csv")

    ind = {}
    n = len(freq)
    ind["inventario"] = {
        "Frequencia": {"linhas_com_dado": n + 1, "lancamentos": n, "campos": 5},
        "CadastroFamilias": {"linhas_com_dado": len(fam) + 1, "registros": len(fam), "campos": 12},
        "Participantes": {"linhas": len(part), "pessoas_distintas": len(set(p["id_participante"] for p in t_part))
                          + sum(1 for r in rej if r["arquivo"] == "Participantes" and r["regra"] == "RN-02"),
                          "campos": 8},
        "Oficinas": {"registros": len(oficinas), "campos": 9},
        "Doacoes": {"registros": len(doa), "campos": 8},
        "doacoes_2026.csv": {"registros": len(tr.cg.carregar_csv(tr.DOACOES_2026)), "campos": 8},
        "Encaminhamentos": {"registros": len(enc), "campos": 6},
        "periodo_frequencia": [min(r["data_encontro"] for r in t_freq), max(r["data_encontro"] for r in t_freq)],
    }

    # Conformidade de formato - data da frequencia em aaaa-mm-dd
    antes = sum(1 for l in freq if isinstance(l[0], str) and ISO.match(l[0].strip()))
    ind["formato_data_frequencia"] = {"antes": [antes, n, pct(antes, n)],
                                      "depois": [len(t_freq), len(t_freq), 100.0],
                                      "formatos_encontrados": collections.Counter(
                                          re.sub(r"[a-zA-Z]+", "a", re.sub(r"\d", "9", str(l[0]))) for l in freq
                                      ).most_common()}
    # Consistencia - marca de presenca dentro de presente/falta/justificada
    dominio = {"presente", "falta", "justificada"}
    antes = sum(1 for l in freq if l[3] is not None and str(l[3]).strip() in dominio)
    ind["presenca_no_dominio"] = {"antes": [antes, n, pct(antes, n)], "depois": [len(t_freq), len(t_freq), 100.0],
                                  "marcas_distintas": len({str(l[3]) for l in freq}),
                                  "marcas": collections.Counter("(vazio)" if l[3] is None else str(l[3])
                                                                for l in freq).most_common()}
    # Consistencia referencial - frequencia aponta para oficina e participante cadastrados, por codigo
    antes = sum(1 for l in freq if cg.normalizar_codigo(l[1], "OF") in oficinas
                and str(l[2]).strip() in codigos_part)
    ind["referencia_por_codigo"] = {"antes": [antes, n, pct(antes, n)], "depois": [len(t_freq), len(t_freq), 100.0],
                                    "participante_por_nome": sum(1 for l in freq if l[2] and not cg.normalizar_codigo(l[2], "P")),
                                    "oficina_por_nome": sum(1 for l in freq if l[1] and not cg.normalizar_codigo(l[1], "OF"))}
    # Unicidade - participantes
    dist = ind["inventario"]["Participantes"]["pessoas_distintas"]
    ind["unicidade_participantes"] = {"antes": [dist, len(part), pct(dist, len(part))],
                                      "depois": [len(t_part), len(t_part), 100.0]}
    # Completude - familia do participante
    com_fam = sum(1 for l in part if cg.normalizar_codigo(l[2], "F"))
    ind["completude_familia_participante"] = {"antes": [com_fam, len(part), pct(com_fam, len(part))],
                                              "depois": [len(t_part), len(t_part), 100.0]}
    # Completude - quem lancou a presenca (RF-10)
    antes = sum(1 for l in freq if not cg.eh_ausente(l[4]))
    depois = sum(1 for r in t_freq if r["id_profissional"])
    ind["completude_quem_lancou"] = {"antes": [antes, n, pct(antes, n)], "depois": [depois, len(t_freq), pct(depois, len(t_freq))]}
    # Completude - situacao do encaminhamento
    antes = sum(1 for l in enc if not cg.eh_ausente(l[4]))
    depois = sum(1 for r in t_enc if r["situacao"])
    ind["completude_situacao_encaminhamento"] = {"antes": [antes, len(enc), pct(antes, len(enc))],
                                                 "depois": [depois, len(t_enc), pct(depois, len(t_enc))]}
    # Completude - bairro da familia
    antes = sum(1 for l in fam if not cg.eh_ausente(l[5]))
    depois = sum(1 for r in t_fam if r["bairro"])
    ind["completude_bairro"] = {"antes": [antes, len(fam), pct(antes, len(fam))],
                                "depois": [depois, len(t_fam), pct(depois, len(t_fam))]}
    # Conformidade - telefone com 10 ou 11 digitos no padrao (62) 99999-9999
    padrao = re.compile(r"\(\d{2}\) \d{4,5}-\d{4}$")
    antes = sum(1 for l in fam if l[6] and padrao.match(str(l[6]).strip()))
    depois = sum(1 for r in t_fam if r["telefone"])
    ind["formato_telefone"] = {"antes": [antes, len(fam), pct(antes, len(fam))],
                               "depois": [depois, len(t_fam), pct(depois, len(t_fam))]}
    # Conformidade - renda como numero
    antes = sum(1 for l in fam if isinstance(l[8], (int, float)))
    depois = sum(1 for r in t_fam if r["renda_familiar"])
    ind["formato_renda"] = {"antes": [antes, len(fam), pct(antes, len(fam))],
                            "depois": [depois, len(t_fam), pct(depois, len(t_fam))],
                            "sem_valor_recuperavel": len(t_fam) - depois}
    # Atualidade - ultima frequencia digitada x entradas recentes
    ind["atualidade"] = {"ultima_frequencia": ind["inventario"]["periodo_frequencia"][1],
                         "participantes_que_entraram_em_2026": sum(1 for r in t_part if r["data_entrada"].startswith("2026")),
                         "datas_futuras_doacoes_encaminhamentos": sum(
                             1 for r in rej if r["regra"] == "QI-03" and r["arquivo"] != "Frequencia")}
    ind["rejeicoes_por_regra"] = collections.Counter("%s|%s" % (r["arquivo"], r["regra"]) for r in rej)
    with open(os.path.join(cg.TRATADOS, "indicadores_qualidade.json"), "w", encoding="utf-8") as fh:
        json.dump(ind, fh, ensure_ascii=False, indent=1)
    for k, v in ind.items():
        if isinstance(v, dict) and "antes" in v:
            print("%-36s antes %s  depois %s" % (k, v["antes"], v["depois"]))
    return ind


if __name__ == "__main__":
    main()
