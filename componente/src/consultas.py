# -*- coding: utf-8 -*-
"""As dez perguntas de negocio (PN-01 a PN-10) e o resumo trimestral (RF-09).

O componente nao acessa o banco: responde lendo os CSV de dados/tratados/,
que sao os mesmos arquivos carregados no PostgreSQL. Os criterios sao os de
banco/03_consultas_de_negocio.sql, para que os dois caminhos deem o mesmo
numero:
  * periodo de referencia: 01/10/2025 a 31/12/2025 (4o trimestre de 2025);
  * atendido = pelo menos um registro 'presente' no periodo (RN-05);
  * taxa de presenca = presentes / todos os registros do periodo;
  * tres faltas consecutivas = tres registros seguidos do participante na
    mesma oficina, em ordem de data, todos 'falta' (justificada interrompe);
  * vagas ocupadas = participantes distintos com registro na oficina no periodo.

Cada funcao pnXX devolve uma lista de dicionarios (as linhas da resposta),
no mesmo formato de um resultado de SELECT.
"""

import datetime as dt
import os
import sys
import textwrap
from decimal import Decimal, ROUND_HALF_UP

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from busca import ordenacao_por_insercao  # noqa: E402
from carregador import TRATADOS, carregar_csv, chave  # noqa: E402
from indice import buscar_no_indice, indexar_por_chave  # noqa: E402

INICIO = dt.date(2025, 10, 1)
FIM = dt.date(2025, 12, 31)
PARTICIPANTE_EXEMPLO = "P186"

ARQUIVOS = ("participante", "frequencia", "oficina", "familia", "profissional",
            "doacao", "encaminhamento")

CRITERIO_RN05 = ("Atendido no trimestre e o participante com pelo menos um registro de "
                 "presenca no periodo (RN-05). Falta e falta justificada nao contam como "
                 "atendimento.")


# ---------------------------------------------------------------------------
# Leitura e apoio
# ---------------------------------------------------------------------------
def carregar_base(pasta=TRATADOS):
    """Le os sete CSV tratados. Devolve {'participante': [...], 'frequencia': [...], ...}."""
    return {nome: carregar_csv(os.path.join(pasta, nome + ".csv")) for nome in ARQUIVOS}


def data(texto):
    """'2025-10-01' -> date; vazio -> None (no banco, o vazio vira NULL)."""
    return dt.date.fromisoformat(texto) if texto else None


def nulo(texto):
    """Campo vazio do CSV equivale a NULL no banco."""
    return texto if texto not in ("", None) else None


def percentual(parte, total, casas=1):
    """100 * parte / total arredondado como o ROUND do PostgreSQL (meio para cima).

    O round() do Python arredonda 6.25 para 6.2; o banco da 6.3. Com Decimal
    e ROUND_HALF_UP os dois concordam.
    """
    if not total:
        return None
    valor = Decimal(100 * parte) / Decimal(total)
    return valor.quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def frequencias_no_periodo(base, inicio=INICIO, fim=FIM):
    return [f for f in base["frequencia"] if inicio <= data(f["data_encontro"]) <= fim]


def _por_codigo(registros, campo):
    """Indice codigo -> registro (codigos sao chave primaria, um registro por chave)."""
    return {k: v[0] for k, v in indexar_por_chave(registros, campo).items()}


# ---------------------------------------------------------------------------
# PN-01 a PN-10
# ---------------------------------------------------------------------------
def pn01(base, inicio=INICIO, fim=FIM):
    """Quantos participantes distintos foram atendidos no trimestre?"""
    atendidos = set()
    for f in frequencias_no_periodo(base, inicio, fim):
        if f["presenca"] == "presente":
            atendidos.add(f["id_participante"])
    return [{"participantes_atendidos": len(atendidos), "criterio": CRITERIO_RN05}]


def pn02(base, inicio=INICIO, fim=FIM):
    """Qual a taxa de presenca de cada oficina no periodo?"""
    oficinas = _por_codigo(base["oficina"], "id_oficina")
    contagem = {}
    for f in frequencias_no_periodo(base, inicio, fim):
        c = contagem.setdefault(f["id_oficina"], {"presente": 0, "falta": 0, "justificada": 0})
        c[f["presenca"]] += 1
    linhas = []
    for codigo, c in contagem.items():
        total = c["presente"] + c["falta"] + c["justificada"]
        linhas.append({"id_oficina": codigo, "oficina": oficinas[codigo]["nome"],
                       "presentes": c["presente"], "faltas": c["falta"],
                       "justificadas": c["justificada"], "registros": total,
                       "taxa_presenca_pct": percentual(c["presente"], total)})
    return ordenacao_por_insercao(linhas, chave=lambda l: (l["taxa_presenca_pct"], l["id_oficina"]))


def pn03(base):
    """Quais participantes faltaram a tres encontros consecutivos?

    Usa toda a base (como o SQL, sem filtro de periodo). Agrupa por
    participante e oficina, ordena cada grupo por data e conta faltas
    seguidas; uma presenca ou justificada zera a contagem.
    """
    participantes = _por_codigo(base["participante"], "id_participante")
    oficinas = _por_codigo(base["oficina"], "id_oficina")
    grupos = {}
    for f in base["frequencia"]:
        grupos.setdefault((f["id_participante"], f["id_oficina"]), []).append(f)

    linhas = []
    for (p, o), registros in grupos.items():
        registros = ordenacao_por_insercao(registros, chave=lambda r: r["data_encontro"])
        sequencia = []
        for r in registros + [None]:          # None fecha a ultima sequencia
            if r is not None and r["presenca"] == "falta":
                sequencia.append(r)
                continue
            if len(sequencia) >= 3:
                linhas.append({"id_participante": p, "participante": participantes[p]["nome"],
                               "id_oficina": o, "oficina": oficinas[o]["nome"],
                               "primeira_falta": sequencia[0]["data_encontro"],
                               "ultima_falta": sequencia[-1]["data_encontro"],
                               "faltas_seguidas": len(sequencia)})
            sequencia = []
    # ultima_falta decrescente e, no empate, codigo crescente
    linhas = ordenacao_por_insercao(linhas, chave=lambda l: l["id_participante"])
    return ordenacao_por_insercao(linhas, chave=lambda l: -data(l["ultima_falta"]).toordinal())


def pn04(base):
    """Quantas familias ativas ha em cada bairro?"""
    contagem = {}
    for f in base["familia"]:
        if f["situacao"] == "ativo":
            bairro = nulo(f["bairro"]) or "(bairro nao informado)"
            contagem[bairro] = contagem.get(bairro, 0) + 1
    linhas = [{"bairro": b, "familias_ativas": n} for b, n in contagem.items()]
    # o desempate por bairro depende da collation do banco; aqui, ordem sem acento
    linhas = ordenacao_por_insercao(linhas, chave=lambda l: chave(l["bairro"]))
    return ordenacao_por_insercao(linhas, chave=lambda l: -l["familias_ativas"])


def pn05(base, id_participante=PARTICIPANTE_EXEMPLO):
    """Qual o historico completo de atendimento de um participante?"""
    oficinas = _por_codigo(base["oficina"], "id_oficina")
    profissionais = _por_codigo(base["profissional"], "id_profissional")
    linhas = []
    for f in buscar_no_indice(indexar_por_chave(base["frequencia"], "id_participante"), id_participante):
        quem = profissionais.get(f["id_profissional"])
        linhas.append({"data": f["data_encontro"], "tipo": "oficina",
                       "descricao": oficinas[f["id_oficina"]]["nome"], "situacao": f["presenca"],
                       "registrado_por": quem["nome"] if quem else "(nao informado)"})
    for e in buscar_no_indice(indexar_por_chave(base["encaminhamento"], "id_participante"), id_participante):
        descricao = e["servico"] + (" - " + e["orgao"] if nulo(e["orgao"]) else "")
        linhas.append({"data": e["data_encaminhamento"], "tipo": "encaminhamento",
                       "descricao": descricao, "situacao": nulo(e["situacao"]) or "(nao informado)",
                       "registrado_por": "-"})
    return ordenacao_por_insercao(linhas, chave=lambda l: (l["data"], l["tipo"]))


def pn06(base, inicio=INICIO, fim=FIM):
    """Quais oficinas operam com menos de 60% das vagas ocupadas?"""
    distintos = {}
    for f in frequencias_no_periodo(base, inicio, fim):
        distintos.setdefault(f["id_oficina"], set()).add(f["id_participante"])
    linhas = []
    for o in base["oficina"]:
        vagas = int(o["vagas"])
        ocupadas = len(distintos.get(o["id_oficina"], ()))
        if ocupadas * 10 < 6 * vagas:            # ocupadas < 0,6 * vagas, sem float
            linhas.append({"id_oficina": o["id_oficina"], "oficina": o["nome"], "vagas": vagas,
                           "participantes_no_periodo": ocupadas,
                           "ocupacao_pct": percentual(ocupadas, vagas)})
    return ordenacao_por_insercao(linhas, chave=lambda l: (l["ocupacao_pct"], l["id_oficina"]))


def pn07(base):
    """Quantos encaminhamentos foram feitos por orgao e em que situacao estao?"""
    contagem = {}
    for e in base["encaminhamento"]:
        k = (nulo(e["orgao"]) or "(orgao nao informado)", nulo(e["situacao"]) or "(situacao nao informada)")
        contagem[k] = contagem.get(k, 0) + 1
    linhas = [{"orgao": o, "situacao": s, "encaminhamentos": n} for (o, s), n in contagem.items()]
    linhas = ordenacao_por_insercao(linhas, chave=lambda l: (-l["encaminhamentos"], l["situacao"]))
    return ordenacao_por_insercao(linhas, chave=lambda l: chave(l["orgao"]))


def pn08(base, inicio=INICIO, fim=FIM):
    """Qual o valor estimado das doacoes recebidas por tipo, no periodo?"""
    por_tipo = {}
    for d in base["doacao"]:
        if inicio <= data(d["data_doacao"]) <= fim:
            t = por_tipo.setdefault(d["tipo"], {"tipo": d["tipo"], "doacoes": 0,
                                                "com_valor_informado": 0,
                                                "valor_estimado_total": Decimal("0.00")})
            t["doacoes"] += 1
            if nulo(d["valor_estimado"]):
                t["com_valor_informado"] += 1
                t["valor_estimado_total"] += Decimal(d["valor_estimado"])
    linhas = ordenacao_por_insercao(list(por_tipo.values()), chave=lambda l: l["tipo"])
    return ordenacao_por_insercao(linhas, chave=lambda l: -l["valor_estimado_total"])


def pn09(base, inicio=INICIO, fim=FIM):
    """Quais participantes estao sem registro de frequencia ha mais de 30 dias?

    Referencia: o fim do periodo. Entram so participantes 'ativo', inclusive
    quem nunca teve registro (ultimo_registro vazio).
    """
    ultimo = {}
    for f in base["frequencia"]:
        d = data(f["data_encontro"])
        if f["id_participante"] not in ultimo or d > ultimo[f["id_participante"]]:
            ultimo[f["id_participante"]] = d
    limite = fim - dt.timedelta(days=30)
    linhas = []
    for p in base["participante"]:
        if p["situacao"] != "ativo":
            continue
        u = ultimo.get(p["id_participante"])
        if u is None or u < limite:
            linhas.append({"id_participante": p["id_participante"], "participante": p["nome"],
                           "ultimo_registro": u.isoformat() if u else None,
                           "dias_sem_registro": (fim - u).days if u else None})
    linhas = ordenacao_por_insercao(linhas, chave=lambda l: l["id_participante"])
    # sem registro primeiro (NULLS FIRST), depois do mais antigo ao mais recente
    return ordenacao_por_insercao(linhas, chave=lambda l: l["ultimo_registro"] or "")


def pn10(base, inicio=INICIO, fim=FIM):
    """Quantos atendimentos foram realizados em cada mes do trimestre?"""
    meses = {}
    for f in frequencias_no_periodo(base, inicio, fim):
        if f["presenca"] == "presente":
            m = meses.setdefault(f["data_encontro"][:7], {"atendimentos": 0, "participantes": set()})
            m["atendimentos"] += 1
            m["participantes"].add(f["id_participante"])
    linhas = [{"mes": mes, "atendimentos": m["atendimentos"],
               "participantes_distintos": len(m["participantes"])} for mes, m in meses.items()]
    return ordenacao_por_insercao(linhas, chave=lambda l: l["mes"])


PERGUNTAS = [
    ("PN-01", "Quantos participantes distintos foram atendidos no trimestre?", pn01),
    ("PN-02", "Qual a taxa de presenca de cada oficina no periodo?", pn02),
    ("PN-03", "Quais participantes faltaram a tres encontros consecutivos?", pn03),
    ("PN-04", "Quantas familias ativas ha em cada bairro?", pn04),
    ("PN-05", "Qual o historico completo de atendimento de um participante? (exemplo: %s)"
     % PARTICIPANTE_EXEMPLO, pn05),
    ("PN-06", "Quais oficinas operam com menos de 60% das vagas ocupadas?", pn06),
    ("PN-07", "Quantos encaminhamentos foram feitos por orgao e em que situacao estao?", pn07),
    ("PN-08", "Qual o valor estimado das doacoes recebidas por tipo, no periodo?", pn08),
    ("PN-09", "Quais participantes estao sem registro de frequencia ha mais de 30 dias?", pn09),
    ("PN-10", "Quantos atendimentos foram realizados em cada mes do trimestre?", pn10),
]


# ---------------------------------------------------------------------------
# Exibicao
# ---------------------------------------------------------------------------
def formatar_tabela(linhas, colunas=None, largura_max=45):
    """Monta uma tabela de texto com as linhas (lista de dicionarios)."""
    if not linhas:
        return "(nenhuma linha)"
    colunas = colunas or list(linhas[0].keys())

    def celula(valor):
        texto = "" if valor is None else str(valor)
        return texto if len(texto) <= largura_max else texto[:largura_max - 3] + "..."

    tabela = [[celula(l.get(c)) for c in colunas] for l in linhas]
    larguras = [max(len(c), *(len(t[i]) for t in tabela)) for i, c in enumerate(colunas)]
    saida = [" | ".join(c.ljust(larguras[i]) for i, c in enumerate(colunas)),
             "-+-".join("-" * w for w in larguras)]
    for t in tabela:
        saida.append(" | ".join(v.ljust(larguras[i]) for i, v in enumerate(t)))
    saida.append("(%d linha%s)" % (len(linhas), "" if len(linhas) == 1 else "s"))
    return "\n".join(saida)


def responder(codigo, base):
    """Texto com a pergunta e a resposta, pronto para imprimir."""
    for cod, pergunta, funcao in PERGUNTAS:
        if cod == codigo:
            linhas = funcao(base)
            if cod == "PN-01":
                return "[%s] %s\n%d participantes atendidos\nCriterio: %s" % (
                    cod, pergunta, linhas[0]["participantes_atendidos"], CRITERIO_RN05)
            return "[%s] %s\n%s" % (cod, pergunta, formatar_tabela(linhas))
    raise ValueError("pergunta %r nao existe (use PN-01 a PN-10)" % codigo)


# ---------------------------------------------------------------------------
# Resumo trimestral (RF-09) - mesmo conteudo de banco/05_resumo_trimestral.sql
# ---------------------------------------------------------------------------
def resumo_trimestral(base, inicio=INICIO, fim=FIM):
    """Texto do resumo trimestral, com o criterio de contagem da RN-05 declarado."""
    participantes = _por_codigo(base["participante"], "id_participante")
    profissionais = _por_codigo(base["profissional"], "id_profissional")
    periodo = frequencias_no_periodo(base, inicio, fim)
    presentes = [f for f in periodo if f["presenca"] == "presente"]

    linhas = ["INSTITUTO SEMEAR - RESUMO TRIMESTRAL DE ATENDIMENTOS",
              "Periodo: %s a %s" % (inicio.strftime("%d/%m/%Y"), fim.strftime("%d/%m/%Y")),
              "",
              "CRITERIO DE CONTAGEM (RN-05)"]
    linhas += ["  " + t for t in textwrap.wrap(CRITERIO_RN05, 76)]
    linhas += ["  Atendimento = cada registro 'presente'. Fonte: dados/tratados/frequencia.csv,",
               "  a mesma base carregada no banco.",
               "",
               "TOTAIS DO TRIMESTRE",
               "  Participantes atendidos ............ %d" % len({f["id_participante"] for f in presentes}),
               "  Atendimentos registrados ........... %d" % len(presentes),
               "  Registros de frequencia (todos) .... %d" % len(periodo),
               "  Oficinas com atendimento ........... %d" % len({f["id_oficina"] for f in presentes}),
               "  Familias alcancadas ................ %d"
               % len({participantes[f["id_participante"]]["id_familia"] for f in presentes}),
               "",
               "ATENDIDOS POR OFICINA"]
    por_oficina = []
    for o in base["oficina"]:
        registros = [f for f in periodo if f["id_oficina"] == o["id_oficina"]]
        pres = [f for f in registros if f["presenca"] == "presente"]
        taxa = percentual(len(pres), len(registros))
        por_oficina.append({"id_oficina": o["id_oficina"], "oficina": o["nome"],
                            "oficineiro": profissionais[o["id_profissional"]]["nome"],
                            "participantes_atendidos": len({f["id_participante"] for f in pres}),
                            "atendimentos": len(pres),
                            "taxa_presenca_pct": "-" if taxa is None else taxa})
    linhas += ["  " + t for t in formatar_tabela(por_oficina).split("\n")]
    linhas += ["", "ATENDIMENTOS POR MES"]
    linhas += ["  " + t for t in formatar_tabela(pn10(base, inicio, fim)).split("\n")]
    linhas += ["", "Emitido pelo componente SIRCA em %s." % dt.datetime.now().strftime("%d/%m/%Y %H:%M")]
    return "\n".join(linhas)
