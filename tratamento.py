# -*- coding: utf-8 -*-
"""Tratamento da base bruta: dados/brutos/ -> dados/tratados/.

Execute a partir da raiz do repositorio:
    python componente/src/tratamento.py

Gera, em dados/tratados/:
  profissional.csv, familia.csv, participante.csv, oficina.csv,
  frequencia.csv, doacao.csv, encaminhamento.csv  -> carregados no banco
  rejeicoes.csv   -> todo registro que ficou de fora, com a regra violada
  correcoes.csv   -> toda alteracao feita em um valor, com o criterio usado
  relatorio_carga.txt -> lidos, carregados e rejeitados por regra (RNF-01)

Os arquivos brutos nunca sao alterados.
"""

import collections
import csv
import datetime as dt
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import carregador as cg  # noqa: E402

try:
    import openpyxl
except ImportError:  # pragma: no cover
    sys.exit("Instale as dependencias: pip install -r requirements.txt")

PLANILHA = os.path.join(cg.BRUTOS, "Instituto_Semear_planilhas_operacionais_2024-2026.xlsx")
EXPORT_ANTIGO = os.path.join(cg.BRUTOS, "frequencia_export_sistema_antigo.csv")
DOACOES_2026 = os.path.join(cg.BRUTOS, "doacoes_2026.csv")

HOJE = dt.date(2026, 11, 29)      # data de corte da carga (entrega do Ciclo 3)
INICIO_PLAUSIVEL = dt.date(2024, 1, 1)

DIAS = {"segunda": "segunda", "terca": "terca", "quarta": "quarta", "quinta": "quinta", "sexta": "sexta"}
TIPOS_DOACAO = {"alimento": "Alimento", "higiene": "Higiene", "brinquedo": "Brinquedo",
                "material escolar": "Material escolar", "vestuario": "Vestuário",
                "dinheiro": "Dinheiro", "movel": "Móvel"}
SITUACAO_FAMILIA = {"ativo": "ativo", "inativo": "inativo", "desligado": "desligado"}
SITUACAO_PARTICIPANTE = {"ativo": "ativo", "desligado": "desligado", "transferido": "transferido"}
SITUACAO_ENCAMINHAMENTO = {"encaminhado": "encaminhado", "aguardando": "aguardando",
                           "atendido": "atendido", "sem retorno": "sem retorno"}
RETORNO_ENCAMINHAMENTO = {"sim": "sim", "nao": "nao", "parcial": "parcial", "ligar de novo": "ligar de novo"}


DESCRICAO_REGRA = {
    "QI-01": "linha de recado digitada no meio dos dados",
    "QI-02": "codigo ausente ou invalido, sem correspondencia",
    "QI-03": "data ausente, invalida ou fora do periodo (2024 ate a data da carga)",
    "QI-05": "registro duplicado: mesma pessoa ou mesma doacao ja carregada",
    "QI-06": "valor fora do dominio definido",
    "RN-01": "marca de presenca sem equivalencia (vazio ou traco)",
    "RN-02": "participante sem familia identificada",
    "RN-03": "segundo registro do mesmo participante, oficina e data",
    "RF-07": "participante ou oficina inexistente, nao informado ou nao carregado",
}


class Registro:
    """Acumula carregados, rejeicoes e correcoes de um arquivo de origem."""

    def __init__(self):
        self.lidos = collections.Counter()
        self.carregados = collections.Counter()
        self.em_branco = collections.Counter()
        self.rejeicoes = []
        self.correcoes = []

    def rejeitar(self, arquivo, linha, regra, motivo, valor=""):
        self.rejeicoes.append({"arquivo": arquivo, "linha": linha, "regra": regra,
                               "motivo": motivo, "valor_original": str(valor)[:120]})

    def corrigir(self, arquivo, linha, campo, antes, depois, criterio):
        if str(antes) != str(depois):
            self.correcoes.append({"arquivo": arquivo, "linha": linha, "campo": campo,
                                   "antes": "" if antes is None else str(antes),
                                   "depois": "" if depois is None else str(depois),
                                   "criterio": criterio})


def ler_aba(livro, nome):
    linhas = list(livro[nome].iter_rows(values_only=True))
    return linhas[0], [(i + 2, linha) for i, linha in enumerate(linhas[1:])]


def vazia(linha):
    return all(cg.eh_ausente(v) for v in linha)


def eh_recado(linha, coluna_codigo=0):
    """Linha de anotacao: so a primeira coluna preenchida, com texto longo."""
    primeiro = linha[coluna_codigo]
    resto = [v for v in linha[1:] if v not in (None, "")]
    return isinstance(primeiro, str) and len(primeiro) > 25 and not resto


def telefone(valor):
    digitos = re.sub(r"\D", "", str(valor)) if valor is not None else ""
    if len(digitos) == 11:
        return "(%s) %s-%s" % (digitos[:2], digitos[2:7], digitos[7:])
    if len(digitos) == 10:
        return "(%s) %s-%s" % (digitos[:2], digitos[2:6], digitos[6:])
    return None


def texto_data(data):
    return data.isoformat() if data else ""


# ---------------------------------------------------------------------------
def tratar_oficinas(livro, reg):
    _, linhas = ler_aba(livro, "Oficinas")
    oficinas, profissionais = [], {}
    for n, l in linhas:
        if vazia(l):
            reg.em_branco["Oficinas"] += 1
            continue
        reg.lidos["Oficinas"] += 1
        codigo = cg.normalizar_codigo(l[0], "OF")
        nome_prof = re.sub(r"^(prof|ed)\.\s*", "", cg.limpar_texto(l[2]) or "", flags=re.I)
        funcao = "professor" if str(l[2]).lower().startswith("prof") else "educador social"
        if nome_prof not in profissionais:
            profissionais[nome_prof] = {"id_profissional": "PR%02d" % (len(profissionais) + 1),
                                        "nome": nome_prof, "funcao": funcao}
        horas = re.findall(r"(\d{1,2}):(\d{2})", str(l[4] or ""))
        ini = dt.datetime.strptime(str(l[7]), "%m/%Y").date() if l[7] else None
        try:
            fim = dt.datetime.strptime(str(l[8]), "%m/%Y").date()
            proximo = (fim.replace(day=28) + dt.timedelta(days=4))
            fim = proximo - dt.timedelta(days=proximo.day)
        except (TypeError, ValueError):
            if l[8] is not None:
                reg.corrigir("Oficinas", n, "Fim", l[8], "", "texto sem data ('em andamento') vira data_fim vazia")
            fim = None
        dia = DIAS.get(cg.chave(l[3]))
        oficinas.append({"id_oficina": codigo, "nome": cg.limpar_texto(l[1]),
                         "id_profissional": profissionais[nome_prof]["id_profissional"],
                         "dia_semana": dia,
                         "hora_inicio": "%s:%s" % horas[0] if horas else "",
                         "hora_fim": "%s:%s" % horas[1] if len(horas) > 1 else "",
                         "sala": cg.limpar_texto(l[5]), "vagas": int(l[6]),
                         "data_inicio": texto_data(ini), "data_fim": texto_data(fim)})
        reg.carregados["Oficinas"] += 1
    profissionais["Coordenação"] = {"id_profissional": "PR%02d" % (len(profissionais) + 1),
                                    "nome": "Coordenação", "funcao": "coordenacao"}
    return oficinas, profissionais


def tratar_familias(livro, reg):
    _, linhas = ler_aba(livro, "CadastroFamilias")
    familias = {}
    for n, l in linhas:
        if vazia(l):
            reg.em_branco["CadastroFamilias"] += 1
            continue
        reg.lidos["CadastroFamilias"] += 1
        if eh_recado(l):
            reg.rejeitar("CadastroFamilias", n, "QI-01", "linha de recado no meio dos dados", l[0])
            continue
        codigo = cg.normalizar_codigo(l[0], "F")
        if codigo is None:
            reg.rejeitar("CadastroFamilias", n, "QI-02", "codigo de familia invalido", l[0])
            continue
        if codigo in familias:
            reg.rejeitar("CadastroFamilias", n, "QI-05", "codigo de familia repetido", codigo)
            continue
        situacao = SITUACAO_FAMILIA.get(cg.chave(l[10]))
        if situacao is None:
            reg.rejeitar("CadastroFamilias", n, "QI-06", "situacao da familia ausente ou fora do dominio", l[10])
            continue
        reg.corrigir("CadastroFamilias", n, "Situação", l[10], situacao, "caixa e espacos padronizados")
        cadastro = cg.normalizar_data(l[9])
        if cadastro is None or cadastro > HOJE:
            reg.corrigir("CadastroFamilias", n, "Data Cadastro", l[9], "",
                         "QI-03: data de cadastro invalida ou futura vira vazio (familia mantida)")
            cadastro = None
        bairro = cg.limpar_texto(l[5])
        reg.corrigir("CadastroFamilias", n, "Bairro", l[5], bairro, "preenchimento de ausencia vira vazio")
        dep = l[7] if isinstance(l[7], int) else None
        reg.corrigir("CadastroFamilias", n, "Nº Dependentes", l[7], dep, "valor nao numerico vira vazio")
        renda = cg.normalizar_dinheiro(l[8])
        if l[8] is not None and not isinstance(l[8], (int, float)):
            reg.corrigir("CadastroFamilias", n, "Renda Familiar", l[8], renda, "texto monetario convertido em numero")
        fone = telefone(l[6])
        reg.corrigir("CadastroFamilias", n, "Telefone", l[6], fone, "telefone no formato (62) 99999-9999")
        nasc = cg.normalizar_data(l[3], nascimento=True)
        reg.corrigir("CadastroFamilias", n, "Nascimento", l[3], texto_data(nasc), "data no formato aaaa-mm-dd")
        familias[codigo] = {"id_familia": codigo, "responsavel": cg.normalizar_nome(l[1]),
                            "nascimento_responsavel": texto_data(nasc),
                            "endereco": cg.limpar_texto(l[4]), "bairro": bairro or "",
                            "telefone": fone or "", "n_dependentes": "" if dep is None else dep,
                            "renda_familiar": "" if renda is None else "%.2f" % renda,
                            "data_cadastro": texto_data(cadastro), "situacao": situacao}
        reg.carregados["CadastroFamilias"] += 1
    return familias


def tratar_participantes(livro, familias, reg):
    _, linhas = ler_aba(livro, "Participantes")
    participantes, apelidos = {}, {}
    sem_codigo = []
    for n, l in linhas:
        if vazia(l):
            reg.em_branco["Participantes"] += 1
            continue
        reg.lidos["Participantes"] += 1
        codigo = cg.normalizar_codigo(l[0], "P")
        if codigo is None:
            sem_codigo.append((n, l))
            continue
        if codigo in participantes:
            reg.rejeitar("Participantes", n, "QI-05",
                         "codigo repetido: mesma pessoa ja carregada (%s), muda so o formato da data/caixa" % codigo,
                         l[1])
            continue
        id_familia = cg.normalizar_codigo(l[2], "F")
        if id_familia is None or id_familia not in familias:
            reg.rejeitar("Participantes", n, "RN-02",
                         "participante sem familia identificada (codigo da familia: %r)" % l[2], codigo)
            apelidos[codigo] = None   # marca para rejeitar as frequencias dele
            apelidos[cg.chave(l[1])] = ("rejeitado", codigo)
            continue
        situacao = SITUACAO_PARTICIPANTE.get(cg.chave(l[7]))
        if situacao is None:
            reg.rejeitar("Participantes", n, "QI-06", "situacao ausente ou fora do dominio", l[7])
            continue
        nome = cg.normalizar_nome(l[1])
        reg.corrigir("Participantes", n, "Nome", l[1], nome, "espacos e caixa padronizados")
        nasc, entrada = cg.normalizar_data(l[3], nascimento=True), cg.normalizar_data(l[6])
        if entrada and entrada > HOJE:
            reg.corrigir("Participantes", n, "Data Entrada", l[6], "", "QI-03: data de entrada futura vira vazio")
            entrada = None
        reg.corrigir("Participantes", n, "Nascimento", l[3], texto_data(nasc), "data no formato aaaa-mm-dd")
        reg.corrigir("Participantes", n, "Data Entrada", l[6], texto_data(entrada), "data no formato aaaa-mm-dd")
        participantes[codigo] = {"id_participante": codigo, "nome": nome, "id_familia": id_familia,
                                 "nascimento": texto_data(nasc), "escola": cg.limpar_texto(l[4]) or "",
                                 "turma": cg.limpar_texto(l[5]) or "", "data_entrada": texto_data(entrada),
                                 "situacao": situacao, "data_desligamento": ""}
        reg.carregados["Participantes"] += 1
    # Linhas sem codigo: nome abreviado de alguem ja cadastrado na mesma familia?
    for n, l in sem_codigo:
        fam = cg.normalizar_codigo(l[2], "F")
        candidatos = [p for p in participantes.values()
                      if p["id_familia"] == fam and cg.mesmo_nome_abreviado(l[1], p["nome"])]
        if len(candidatos) == 1:
            alvo = candidatos[0]["id_participante"]
            apelidos[cg.chave(l[1])] = alvo
            reg.rejeitar("Participantes", n, "QI-05",
                         "linha sem codigo com nome abreviado: mesma pessoa que %s" % alvo, l[1])
        else:
            reg.rejeitar("Participantes", n, "QI-02", "participante sem codigo e sem correspondencia unica", l[1])
    return participantes, apelidos


def resolver_participante(valor, participantes, apelidos, por_nome):
    """Devolve (codigo, motivo_de_rejeicao)."""
    if cg.eh_ausente(valor):
        return None, ("RF-07", "participante nao informado")
    codigo = cg.normalizar_codigo(valor, "P")
    if codigo:
        if codigo in participantes:
            return codigo, None
        if codigo in apelidos:   # cadastro rejeitado por RN-02
            return None, ("RF-07", "participante %s nao carregado (cadastro rejeitado por RN-02)" % codigo)
        return None, ("RF-07", "participante inexistente (%s)" % codigo)
    k = cg.chave(valor)
    if k in por_nome:
        return por_nome[k], None
    if isinstance(apelidos.get(k), tuple):
        return None, ("RF-07", "participante %s nao carregado (cadastro rejeitado por RN-02)" % apelidos[k][1])
    if apelidos.get(k):
        return apelidos[k], None
    candidatos = [c for c, p in participantes.items() if cg.mesmo_nome_abreviado(valor, p["nome"])]
    if len(candidatos) == 1:
        return candidatos[0], None
    if len(candidatos) > 1:
        return None, ("RF-07", "nome abreviado ambiguo (%s)" % ", ".join(sorted(candidatos)))
    return None, ("RF-07", "participante nao identificado pelo nome")


def tratar_frequencia(livro, oficinas, profissionais, participantes, apelidos, reg):
    _, linhas = ler_aba(livro, "Frequencia")
    of_por_nome = {cg.chave(o["nome"]): o["id_oficina"] for o in oficinas}
    codigos_of = {o["id_oficina"] for o in oficinas}
    por_nome = {cg.chave(p["nome"]): c for c, p in participantes.items()}
    prof_por_primeiro = {cg.chave(nome).split()[0]: p["id_profissional"]
                         for nome, p in profissionais.items() if nome != "Coordenação"}
    prof_por_primeiro["coordenacao"] = profissionais["Coordenação"]["id_profissional"]
    vistos, frequencias = {}, []
    for n, l in linhas:
        if vazia(l):
            reg.em_branco["Frequencia"] += 1
            continue
        reg.lidos["Frequencia"] += 1
        if eh_recado(l):
            reg.rejeitar("Frequencia", n, "QI-01", "linha de recado no meio dos dados", l[0])
            continue
        data = cg.normalizar_data(l[0])
        if data is None or data < INICIO_PLAUSIVEL or data > HOJE:
            reg.rejeitar("Frequencia", n, "QI-03", "data ausente, invalida ou fora do periodo", l[0])
            continue
        oficina = cg.normalizar_codigo(l[1], "OF") or of_por_nome.get(cg.chave(l[1]))
        if oficina not in codigos_of:
            reg.rejeitar("Frequencia", n, "RF-07", "oficina inexistente ou nao informada", l[1])
            continue
        if not cg.normalizar_codigo(l[1], "OF"):
            reg.corrigir("Frequencia", n, "Oficina", l[1], oficina, "nome da oficina trocado pelo codigo")
        participante, erro = resolver_participante(l[2], participantes, apelidos, por_nome)
        if erro:
            reg.rejeitar("Frequencia", n, erro[0], erro[1], l[2])
            continue
        if cg.normalizar_codigo(l[2], "P") != participante:
            reg.corrigir("Frequencia", n, "Participante", l[2], participante, "nome do participante trocado pelo codigo")
        presenca = cg.normalizar_presenca(l[3])
        if presenca == "indefinido":
            reg.rejeitar("Frequencia", n, "RN-01", "marca de presenca sem equivalencia (vazio ou traco)", l[3])
            continue
        reg.corrigir("Frequencia", n, "Presença", l[3], presenca, "RN-01: tabela de equivalencia das marcas")
        chave_rn03 = (participante, oficina, data)
        if chave_rn03 in vistos:
            reg.rejeitar("Frequencia", n, "RN-03",
                         "segundo registro do mesmo participante, oficina e data (o primeiro esta na linha %d)"
                         % vistos[chave_rn03], "%s %s %s" % chave_rn03)
            continue
        vistos[chave_rn03] = n
        quem = prof_por_primeiro.get(cg.chave(l[4]).split()[0]) if not cg.eh_ausente(l[4]) else None
        if quem is None:
            reg.corrigir("Frequencia", n, "Registrado por", l[4], "", "quem lancou nao informado no caderno")
        frequencias.append({"id_participante": participante, "id_oficina": oficina,
                            "data_encontro": data.isoformat(), "presenca": presenca,
                            "id_profissional": quem or "", "origem": "carga_inicial", "linha_origem": n})
        reg.carregados["Frequencia"] += 1
    return frequencias


def conferir_export_antigo(livro):
    """O export do sistema antigo traz os mesmos lancamentos da aba Frequencia?"""
    _, linhas = ler_aba(livro, "Frequencia")
    aba = [l for _, l in linhas if not vazia(l) and not eh_recado(l)]
    antigo = cg.carregar_csv(EXPORT_ANTIGO, encoding="latin-1", separador=";")
    iguais = 0
    for a, b in zip(aba, antigo):
        if (cg.normalizar_data(a[0]) == cg.normalizar_data(b["DATA"])
                and cg.chave(a[1]) == cg.chave(b["OFICINA"]) and cg.chave(a[2]) == cg.chave(b["PARTICIPANTE"])
                and cg.chave(a[3]) == cg.chave(b["PRESENCA"]) and cg.chave(a[4]) == cg.chave(b["REGISTRADO_POR"])):
            iguais += 1
    return len(aba), len(antigo), iguais


def tratar_doacoes(livro, reg):
    _, linhas = ler_aba(livro, "Doacoes")
    fontes = [("Doacoes", n, l) for n, l in linhas]
    for i, d in enumerate(cg.carregar_csv(DOACOES_2026)):
        fontes.append(("doacoes_2026.csv", i + 2, [d["Data"], d["Doador"], d["Tipo"], d["Item"],
                                                   d["Quantidade"], d["Unidade"], d["Destino"], d["Valor Estimado"]]))
    doacoes, vistos = [], {}
    for arquivo, n, l in fontes:
        if vazia(l):
            reg.em_branco[arquivo] += 1
            continue
        reg.lidos[arquivo] += 1
        data = cg.normalizar_data(l[0])
        if data is None or data < INICIO_PLAUSIVEL or data > HOJE:
            reg.rejeitar(arquivo, n, "QI-03", "data ausente, invalida ou fora do periodo (2024 ate a carga)", l[0])
            continue
        tipo = TIPOS_DOACAO.get(cg.chave(l[2]))
        if tipo is None:
            reg.rejeitar(arquivo, n, "QI-06", "tipo de doacao fora do dominio", l[2])
            continue
        valor = cg.normalizar_dinheiro(l[7])
        if l[7] not in (None, "") and not isinstance(l[7], (int, float)):
            reg.corrigir(arquivo, n, "Valor Estimado", l[7], "" if valor is None else valor,
                         "texto monetario convertido; 'nao informado' vira vazio")
        qtd = l[4] if isinstance(l[4], (int, float)) else cg.normalizar_dinheiro(l[4])
        if l[4] not in (None, "") and qtd is None:
            reg.corrigir(arquivo, n, "Quantidade", l[4], "", "quantidade nao numerica ('varias') vira vazio")
        k = (data, cg.chave(l[1]), tipo, cg.chave(l[3]), valor)
        if k in vistos:
            reg.rejeitar(arquivo, n, "QI-05", "mesma doacao ja lida em %s, linha %d" % vistos[k], l[1])
            continue
        vistos[k] = (arquivo, n)
        doacoes.append({"data_doacao": data.isoformat(), "doador": cg.limpar_texto(l[1]) or "",
                        "tipo": tipo, "item": cg.limpar_texto(l[3]) or "",
                        "quantidade": "" if qtd is None else qtd, "unidade": cg.limpar_texto(l[5]) or "",
                        "destino": cg.limpar_texto(l[6]) or "",
                        "valor_estimado": "" if valor is None else "%.2f" % valor,
                        "origem_arquivo": "planilha" if arquivo == "Doacoes" else "csv_2026"})
        reg.carregados[arquivo] += 1
    return doacoes


def tratar_encaminhamentos(livro, participantes, apelidos, reg):
    _, linhas = ler_aba(livro, "Encaminhamentos")
    por_nome = {cg.chave(p["nome"]): c for c, p in participantes.items()}
    saida = []
    for n, l in linhas:
        if vazia(l):
            reg.em_branco["Encaminhamentos"] += 1
            continue
        reg.lidos["Encaminhamentos"] += 1
        data = cg.normalizar_data(l[0])
        if data is None or data < INICIO_PLAUSIVEL or data > HOJE:
            reg.rejeitar("Encaminhamentos", n, "QI-03", "data ausente, invalida ou fora do periodo", l[0])
            continue
        participante, erro = resolver_participante(l[1], participantes, apelidos, por_nome)
        if erro:
            reg.rejeitar("Encaminhamentos", n, erro[0], erro[1], l[1])
            continue
        situacao = SITUACAO_ENCAMINHAMENTO.get(cg.chave(l[4]))
        retorno = RETORNO_ENCAMINHAMENTO.get(cg.chave(l[5]))
        reg.corrigir("Encaminhamentos", n, "Situação", l[4], situacao or "", "caixa padronizada; traco/vazio vira vazio")
        reg.corrigir("Encaminhamentos", n, "Retorno", l[5], retorno or "", "caixa padronizada; NAO INFORMADO vira vazio")
        saida.append({"data_encaminhamento": data.isoformat(), "id_participante": participante,
                      "servico": cg.limpar_texto(l[2]) or "", "orgao": cg.limpar_texto(l[3]) or "",
                      "situacao": situacao or "", "retorno": retorno or ""})
        reg.carregados["Encaminhamentos"] += 1
    return saida


def gravar(nome, linhas, campos):
    os.makedirs(cg.TRATADOS, exist_ok=True)
    with open(os.path.join(cg.TRATADOS, nome), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=campos, extrasaction="ignore")
        w.writeheader()
        w.writerows(linhas)


def relatorio(reg, conferencia):
    por_regra = collections.Counter((r["arquivo"], r["regra"]) for r in reg.rejeicoes)
    descricao = {k: DESCRICAO_REGRA[k[1]] for k in por_regra}
    linhas = ["RELATORIO DE CARGA - SIRCA / Instituto Semear",
              "Gerado por componente/src/tratamento.py em %s" % dt.datetime.now().strftime("%d/%m/%Y %H:%M"),
              "Regra: todo registro lido termina carregado ou rejeitado com motivo (RNF-01).", ""]
    ok = True
    for arquivo in reg.lidos:
        rej = sum(v for (a, _), v in por_regra.items() if a == arquivo)
        fecha = reg.lidos[arquivo] == reg.carregados[arquivo] + rej
        ok = ok and fecha
        linhas.append("%-18s lidos %5d | carregados %5d | rejeitados %4d | linhas em branco ignoradas %d | %s"
                      % (arquivo, reg.lidos[arquivo], reg.carregados[arquivo], rej, reg.em_branco[arquivo],
                         "confere" if fecha else "NAO CONFERE"))
        for (a, regra), v in sorted(por_regra.items()):
            if a == arquivo:
                linhas.append("      %-6s %4d  %s" % (regra, v, descricao[(a, regra)]))
    linhas += ["", "Total: lidos %d | carregados %d | rejeitados %d | correcoes de valor registradas %d"
               % (sum(reg.lidos.values()), sum(reg.carregados.values()), len(reg.rejeicoes), len(reg.correcoes)),
               "Fechamento lidos = carregados + rejeitados: %s" % ("OK" if ok else "FALHOU"), "",
               "Conferencia do export do sistema antigo (frequencia_export_sistema_antigo.csv):",
               "  aba Frequencia: %d lancamentos | export: %d | iguais apos normalizar data, caixa, acento e espacos: %d"
               % conferencia,
               "  Decisao: o export e uma copia dos mesmos lancamentos; carregar os dois duplicaria a base.",
               "  A aba Frequencia e a fonte carregada; o export serve de conferencia."]
    texto = "\n".join(linhas) + "\n"
    with open(os.path.join(cg.TRATADOS, "relatorio_carga.txt"), "w", encoding="utf-8") as fh:
        fh.write(texto)
    return texto, ok


def main():
    livro = openpyxl.load_workbook(PLANILHA, data_only=True)
    reg = Registro()
    oficinas, profissionais = tratar_oficinas(livro, reg)
    familias = tratar_familias(livro, reg)
    participantes, apelidos = tratar_participantes(livro, familias, reg)
    frequencias = tratar_frequencia(livro, oficinas, profissionais, participantes, apelidos, reg)
    doacoes = tratar_doacoes(livro, reg)
    encaminhamentos = tratar_encaminhamentos(livro, participantes, apelidos, reg)
    conferencia = conferir_export_antigo(livro)

    gravar("profissional.csv", profissionais.values(), ["id_profissional", "nome", "funcao"])
    gravar("familia.csv", familias.values(), ["id_familia", "responsavel", "nascimento_responsavel", "endereco",
                                              "bairro", "telefone", "n_dependentes", "renda_familiar",
                                              "data_cadastro", "situacao"])
    gravar("participante.csv", participantes.values(), ["id_participante", "nome", "id_familia", "nascimento",
                                                        "escola", "turma", "data_entrada", "situacao",
                                                        "data_desligamento"])
    gravar("oficina.csv", oficinas, ["id_oficina", "nome", "id_profissional", "dia_semana", "hora_inicio",
                                     "hora_fim", "sala", "vagas", "data_inicio", "data_fim"])
    gravar("frequencia.csv", frequencias, ["id_participante", "id_oficina", "data_encontro", "presenca",
                                           "id_profissional", "origem"])
    gravar("doacao.csv", doacoes, ["data_doacao", "doador", "tipo", "item", "quantidade", "unidade", "destino",
                                   "valor_estimado", "origem_arquivo"])
    gravar("encaminhamento.csv", encaminhamentos, ["data_encaminhamento", "id_participante", "servico", "orgao",
                                                   "situacao", "retorno"])
    gravar("rejeicoes.csv", reg.rejeicoes, ["arquivo", "linha", "regra", "motivo", "valor_original"])
    gravar("correcoes.csv", reg.correcoes, ["arquivo", "linha", "campo", "antes", "depois", "criterio"])
    texto, ok = relatorio(reg, conferencia)
    print(texto)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
