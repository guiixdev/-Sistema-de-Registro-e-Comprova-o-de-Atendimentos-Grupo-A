-- =============================================================================
-- 05 - RESUMO TRIMESTRAL DE ATENDIMENTOS (RF-09) - criterio RN-05 declarado
-- Projeto Integrador 2026/2 - SIRCA - Instituto Semear - Equipe A
-- =============================================================================
-- Relatorio para o mantenedor e para a Secretaria. Os dois passam a contar a
-- mesma coisa, do mesmo jeito, a partir da mesma base.
-- Para outro trimestre, troque as duas datas da CTE "periodo".
-- =============================================================================

-- [R1 - Cabecalho e criterio de contagem]
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT 'Instituto Semear - Resumo trimestral de atendimentos' AS relatorio,
       TO_CHAR(inicio, 'DD/MM/YYYY') || ' a ' || TO_CHAR(fim, 'DD/MM/YYYY') AS periodo,
       'Criterio de contagem (RN-05): atendido no trimestre e o participante com pelo menos '
       || 'um registro de presenca no periodo. Falta e falta justificada nao contam como atendimento.' AS criterio
  FROM periodo;

-- [R2 - Totais do trimestre]
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT COUNT(DISTINCT f.id_participante) FILTER (WHERE f.presenca = 'presente') AS participantes_atendidos,
       COUNT(*) FILTER (WHERE f.presenca = 'presente')                          AS atendimentos_registrados,
       COUNT(*)                                                                  AS registros_de_frequencia,
       COUNT(DISTINCT f.id_oficina) FILTER (WHERE f.presenca = 'presente')       AS oficinas_com_atendimento,
       COUNT(DISTINCT pa.id_familia) FILTER (WHERE f.presenca = 'presente')      AS familias_alcancadas
  FROM frequencia f
  JOIN participante pa ON pa.id_participante = f.id_participante
  JOIN periodo p ON f.data_encontro BETWEEN p.inicio AND p.fim;

-- [R3 - Atendidos por oficina]
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT o.id_oficina, o.nome AS oficina, pr.nome AS oficineiro,
       COUNT(DISTINCT f.id_participante) FILTER (WHERE f.presenca = 'presente') AS participantes_atendidos,
       COUNT(*) FILTER (WHERE f.presenca = 'presente')                          AS atendimentos,
       ROUND(100.0 * COUNT(*) FILTER (WHERE f.presenca = 'presente') / NULLIF(COUNT(f.id_frequencia), 0), 1)
                                                                                 AS taxa_presenca_pct
  FROM oficina o
  JOIN profissional pr ON pr.id_profissional = o.id_profissional
  CROSS JOIN periodo p
  LEFT JOIN frequencia f ON f.id_oficina = o.id_oficina AND f.data_encontro BETWEEN p.inicio AND p.fim
 GROUP BY o.id_oficina, o.nome, pr.nome
 ORDER BY o.id_oficina;

-- [R4 - Atendimentos por mes]
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT TO_CHAR(f.data_encontro, 'MM/YYYY') AS mes,
       COUNT(DISTINCT f.id_participante) AS participantes_atendidos,
       COUNT(*) AS atendimentos
  FROM frequencia f, periodo p
 WHERE f.presenca = 'presente' AND f.data_encontro BETWEEN p.inicio AND p.fim
 GROUP BY TO_CHAR(f.data_encontro, 'MM/YYYY'), DATE_TRUNC('month', f.data_encontro)
 ORDER BY DATE_TRUNC('month', f.data_encontro);
