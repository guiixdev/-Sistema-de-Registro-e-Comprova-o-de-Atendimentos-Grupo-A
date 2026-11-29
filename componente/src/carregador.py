# -*- coding: utf-8 -*-
"""Leitura e normalizacao dos registros brutos do Instituto Semear.

As funcoes deste modulo sao usadas em dois lugares:
  * no script de tratamento (tratamento.py), que gera dados/tratados/;
  * no componente, quando le os arquivos tratados para buscar e organizar.

Ler nao e limpar: cada funcao abaixo devolve None quando nao consegue
interpretar o valor, e quem chama decide se rejeita o registro e por qual
regra. Nada e descartado em silencio (RNF-01).
"""

import csv
import datetime as dt
import os
import re
import unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BRUTOS = os.path.join(RAIZ, "dados", "brutos")
TRATADOS = os.path.join(RAIZ, "dados", "tratados")

# Preenchimentos que, na base, significam "nao sei" (nota de proveniencia).
AUSENCIA = {"", "-", "--", "?", "??", "n/i", "ni", "nao informado", "nao informada", "none"}

MESES = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
         "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12}

# Palavras que ficam em minuscula no meio de nomes proprios.
PARTICULAS = {"da", "de", "do", "das", "dos", "e"}

# RN-01 — equivalencia das 16 marcas encontradas na coluna Presenca.
# Proposta da equipe (questao QA-06), levada a validacao na banca.
EQUIVALENCIA_PRESENCA = {
    "p": "presente", "presente": "presente", "1": "presente", "x": "presente",
    "f": "falta", "falta": "falta", "faltou": "falta", "0": "falta",
    "j": "justificada", "justificada": "justificada",
}


def carregar_csv(caminho, encoding="utf-8", separador=","):
    """Le um arquivo csv e devolve uma lista de dicionarios.

    Atencao: o arquivo frequencia_export_sistema_antigo.csv esta em latin-1 e
    usa ponto e virgula como separador.
    """
    with open(caminho, newline="", encoding=encoding) as fh:
        return list(csv.DictReader(fh, delimiter=separador))


def sem_acento(valor):
    """'Conceição' -> 'Conceicao'."""
    return unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode()


def chave(valor):
    """Forma de comparacao: sem acento, minuscula e com um espaco entre palavras."""
    if valor is None:
        return ""
    return re.sub(r"\s+", " ", sem_acento(valor).lower()).strip()


def eh_ausente(valor):
    return valor is None or chave(valor) in AUSENCIA


def normalizar_texto(valor):
    """Remove espacos sobrando e padroniza a caixa (maiusculas). Vazio vira ''.

    E a forma usada para comparar textos digitados de jeitos diferentes.
    """
    if valor is None:
        return ""
    return re.sub(r"\s+", " ", str(valor)).strip().upper()


def limpar_texto(valor):
    """Remove espacos sobrando sem mudar a caixa; devolve None para os
    preenchimentos de ausencia (NAO INFORMADO, n/i, traco, vazio)."""
    if eh_ausente(valor):
        return None
    return re.sub(r"\s+", " ", str(valor)).strip()


def normalizar_nome(valor):
    """Padroniza a caixa de um nome proprio: 'MARIA JOSE DA SILVA' -> 'Maria Jose da Silva'."""
    texto = limpar_texto(valor)
    if texto is None:
        return None
    partes = []
    for i, palavra in enumerate(texto.lower().split(" ")):
        if i > 0 and palavra in PARTICULAS:
            partes.append(palavra)
        else:
            partes.append(palavra[:1].upper() + palavra[1:])
    return " ".join(partes)


def normalizar_data(valor, nascimento=False):
    """Converte as varias formas de data encontradas para date.

    Formatos observados na base: dd/mm/aaaa, aaaa-mm-dd, dd-mm-aa, dd/mm/aa e
    'dd de mmm de aaaa'. Ano com dois digitos e lido como 20aa. So em data de
    nascimento, se 20aa der data futura, vale 19aa (idoso: '08/01/50' -> 1950).
    Devolve None quando nao reconhece; quem chama registra a rejeicao.
    """
    if valor is None:
        return None
    if isinstance(valor, dt.datetime):
        return valor.date()
    if isinstance(valor, dt.date):
        return valor
    texto = str(valor).strip()
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{1,2})[-/](\d{1,2})[-/](\d{2})", texto)
    if m:
        dia, mes, ano = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            data = dt.date(2000 + ano, mes, dia)
            if nascimento and data > dt.date.today():
                data = dt.date(1900 + ano, mes, dia)
            return data
        except ValueError:
            return None
    m = re.fullmatch(r"(\d{1,2}) de ([a-zç]{3})\w* de (\d{4})", chave(texto))
    if m and m.group(2) in MESES:
        try:
            return dt.date(int(m.group(3)), MESES[m.group(2)], int(m.group(1)))
        except ValueError:
            return None
    return None


def normalizar_presenca(valor):
    """Reduz as marcacoes de presenca a um dominio fechado (RN-01).

    Dominio alvo: presente, falta, justificada, indefinido.
    'indefinido' (vazio ou traco) nao tem equivalencia e o registro e rejeitado.
    """
    if valor is None:
        return "indefinido"
    return EQUIVALENCIA_PRESENCA.get(chave(valor), "indefinido")


def normalizar_dinheiro(valor):
    """'R$ 1.412,00', '1.412,00', '25,50', 1412 -> 1412.0. Texto sem numero -> None."""
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return round(float(valor), 2)
    texto = chave(valor).replace("r$", "").replace(" ", "")
    if not re.fullmatch(r"[\d.,]+", texto):
        return None
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return round(float(texto), 2)
    except ValueError:
        return None


def normalizar_codigo(valor, prefixo):
    """' p022 ' -> 'P022'. Devolve None se nao for um codigo do formato esperado."""
    if valor is None:
        return None
    texto = str(valor).strip().upper()
    if re.fullmatch(prefixo + r"\d{2,3}", texto):
        return texto
    return None


def mesmo_nome_abreviado(abreviado, completo):
    """'Celia A. Alves' corresponde a 'Celia Alves Alves'?

    Exige o mesmo primeiro nome, o mesmo ultimo sobrenome e, para cada inicial
    do meio, um nome do meio que comece com ela, na mesma ordem.
    """
    a = chave(abreviado).replace(".", " ").split()
    c = [p for p in chave(completo).split() if p not in PARTICULAS]
    a = [p for p in a if p not in PARTICULAS]
    if len(a) < 2 or len(c) < 2 or a[0] != c[0] or a[-1] != c[-1]:
        return False
    meio = c[1:-1]
    pos = 0
    for inicial in a[1:-1]:
        while pos < len(meio) and not meio[pos].startswith(inicial):
            pos += 1
        if pos == len(meio):
            return False
        pos += 1
    return True
