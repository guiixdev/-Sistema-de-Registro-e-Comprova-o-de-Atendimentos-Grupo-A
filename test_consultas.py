# -*- coding: utf-8 -*-
"""PN-01 a PN-10 lidos dos CSV: os numeros precisam bater com o SQL
(banco/03_consultas_de_negocio.sql rodado no PostgreSQL 16 com os mesmos CSV)."""

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import consultas  # noqa: E402


@pytest.fixture(scope="module")
def base():
    return consultas.carregar_base()


def test_pn01_atendidos_no_trimestre(base):
    assert consultas.pn01(base)[0]["participantes_atendidos"] == 112


def test_pn02_taxa_da_oficina_de_artesanato(base):
    linhas = {l["id_oficina"]: l for l in consultas.pn02(base)}
    of06 = linhas["OF06"]
    assert (of06["presentes"], of06["faltas"], of06["justificadas"], of06["registros"]) == (3, 6, 5, 14)
    assert of06["taxa_presenca_pct"] == Decimal("21.4")
    assert consultas.pn02(base)[0]["id_oficina"] == "OF06"   # menor taxa primeiro


def test_pn03_tres_faltas_seguidas(base):
    linhas = consultas.pn03(base)
    assert [(l["id_participante"], l["id_oficina"]) for l in linhas] == [
        ("P091", "OF12"), ("P081", "OF08"), ("P114", "OF03"),
        ("P111", "OF06"), ("P050", "OF08"), ("P090", "OF04")]
    assert linhas[0]["ultima_falta"] == "2025-10-15"
    assert linhas[0]["faltas_seguidas"] == 3
    assert linhas[3]["faltas_seguidas"] == 4


def test_pn04_familias_ativas_por_bairro(base):
    linhas = consultas.pn04(base)
    assert len(linhas) == 13
    assert linhas[0] == {"bairro": "Vila Rica", "familias_ativas": 14}


def test_pn05_historico_do_participante_exemplo(base):
    linhas = consultas.pn05(base, "P186")
    assert len(linhas) == 26
    assert [l["data"] for l in linhas] == sorted(l["data"] for l in linhas)


def test_pn06_ocupacao_abaixo_de_60(base):
    linhas = consultas.pn06(base)
    assert len(linhas) == 1
    l = linhas[0]
    assert (l["id_oficina"], l["oficina"], l["vagas"], l["participantes_no_periodo"]) == ("OF09", "Dança", 22, 9)
    assert l["ocupacao_pct"] == Decimal("40.9")


def test_pn07_encaminhamentos_por_orgao_e_situacao(base):
    linhas = consultas.pn07(base)
    assert len(linhas) == 25
    assert sum(l["encaminhamentos"] for l in linhas) == len(base["encaminhamento"])


def test_pn08_doacoes_por_tipo(base):
    linhas = {l["tipo"]: l for l in consultas.pn08(base)}
    assert (linhas["Vestuário"]["doacoes"], linhas["Vestuário"]["valor_estimado_total"]) == (3, Decimal("1170.00"))
    mat = linhas["Material escolar"]
    assert (mat["doacoes"], mat["com_valor_informado"], mat["valor_estimado_total"]) == (6, 5, Decimal("1145.90"))


def test_pn09_sem_registro_ha_mais_de_30_dias(base):
    linhas = consultas.pn09(base)
    assert len(linhas) == 106
    ativos = {p["id_participante"] for p in base["participante"] if p["situacao"] == "ativo"}
    assert {l["id_participante"] for l in linhas} <= ativos


def test_pn10_atendimentos_por_mes(base):
    linhas = consultas.pn10(base)
    assert [(l["mes"], l["atendimentos"], l["participantes_distintos"]) for l in linhas] == [
        ("2025-10", 74, 58), ("2025-11", 66, 54), ("2025-12", 35, 30)]


def test_resumo_declara_o_criterio_rn05(base):
    texto = consultas.resumo_trimestral(base)
    assert "CRITERIO DE CONTAGEM (RN-05)" in texto
    assert "pelo menos um registro de" in texto
    assert "Participantes atendidos ............ 112" in texto


def test_percentual_arredonda_como_o_postgresql():
    assert consultas.percentual(1, 16) == Decimal("6.3")      # 6,25 -> 6,3 (round() daria 6,2)
    assert consultas.percentual(3, 14) == Decimal("21.4")
    assert consultas.percentual(0, 0) is None
