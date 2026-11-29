"""Funções de consulta desacopladas do banco de dados.

Recebem uma função executora (por exemplo, cursor.execute adaptado), evitando
fixar nomes de tabelas/colunas sem conferir o esquema SQL oficial do grupo.
"""
from collections import defaultdict
from datetime import date

def resumo_trimestral(registros, ano: int, trimestre: int):
    """Resume registros já consultados, agrupando situações por trimestre.

    Cada registro deve conter data (date ou ISO YYYY-MM-DD) e situacao.
    A regra de negócio RN-05 deve ser validada com a especificação do grupo.
    """
    if trimestre not in (1, 2, 3, 4):
        raise ValueError("Trimestre deve ser 1, 2, 3 ou 4.")
    mes_inicio = 3 * (trimestre - 1) + 1
    mes_fim = mes_inicio + 2
    totais = defaultdict(int)
    for registro in registros:
        data_reg = registro["data"]
        if isinstance(data_reg, str):
            data_reg = date.fromisoformat(data_reg)
        if data_reg.year == ano and mes_inicio <= data_reg.month <= mes_fim:
            situacao = str(registro["situacao"]).upper()
            if situacao not in {"PRESENTE", "FALTA", "JUSTIFICADA"}:
                raise ValueError(f"Situação inválida: {situacao}")
            totais[situacao] += 1
    total = sum(totais.values())
    return {
        "ano": ano, "trimestre": trimestre, "total_registros": total,
        "presentes": totais["PRESENTE"], "faltas": totais["FALTA"],
        "justificadas": totais["JUSTIFICADA"],
        "taxa_presenca_pct": round(totais["PRESENTE"] * 100 / total, 2) if total else 0.0
    }

def executar_consulta(cursor, sql: str, parametros=()):
    """Executa SQL parametrizado e devolve linhas como dicionários."""
    cursor.execute(sql, parametros)
    colunas = [desc[0] for desc in cursor.description] if cursor.description else []
    return [dict(zip(colunas, linha)) for linha in cursor.fetchall()]
