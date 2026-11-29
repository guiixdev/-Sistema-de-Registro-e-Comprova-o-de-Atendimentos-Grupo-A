-- =============================================================================
-- 03 - CONSULTAS DE NEGOCIO - as dez perguntas do quadro fixo do Edital (RF-08)
-- Projeto Integrador 2026/2 - SIRCA - Instituto Semear - Equipe A
-- =============================================================================
-- Cada pergunta e respondida por UMA consulta, sem contagem manual e sem nome
-- digitado a mao. O periodo de referencia fica no inicio de cada consulta
-- (CTE "periodo"): para outro trimestre, troque so as duas datas.
--
-- Periodo usado nesta entrega: 4o trimestre de 2025 (01/10/2025 a 31/12/2025),
-- o trimestre mais recente com lancamentos na base (o ultimo e de 19/12/2025).
--
-- Criterios adotados pela equipe (registrados no documento de requisitos):
--   * atendido = participante com pelo menos um registro 'presente' no periodo (RN-05);
--   * taxa de presenca = presentes / todos os registros (presente + falta + justificada);
--   * "tres encontros consecutivos" = tres registros seguidos do participante na mesma
--     oficina, em ordem de data, todos 'falta' (falta justificada interrompe a sequencia);
--   * vagas ocupadas = participantes distintos com registro na oficina no periodo
--     (a base nao tem tabela de inscricao).
-- =============================================================================

-- [PN-01] Quantos participantes distintos foram atendidos no trimestre?
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT COUNT(DISTINCT f.id_participante) AS participantes_atendidos,
       'Atendido no trimestre: participante com pelo menos um registro de presenca no periodo (RN-05)' AS criterio
  FROM frequencia f, periodo p
 WHERE f.presenca = 'presente'
   AND f.data_encontro BETWEEN p.inicio AND p.fim;

-- [PN-02] Qual a taxa de presenca de cada oficina no periodo?
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT o.id_oficina, o.nome AS oficina,
       COUNT(*) FILTER (WHERE f.presenca = 'presente')    AS presentes,
       COUNT(*) FILTER (WHERE f.presenca = 'falta')       AS faltas,
       COUNT(*) FILTER (WHERE f.presenca = 'justificada') AS justificadas,
       COUNT(*)                                           AS registros,
       ROUND(100.0 * COUNT(*) FILTER (WHERE f.presenca = 'presente') / COUNT(*), 1) AS taxa_presenca_pct
  FROM oficina o
  JOIN frequencia f ON f.id_oficina = o.id_oficina
  JOIN periodo p ON f.data_encontro BETWEEN p.inicio AND p.fim
 GROUP BY o.id_oficina, o.nome
 ORDER BY taxa_presenca_pct, o.id_oficina;

-- [PN-03] Quais participantes faltaram a tres encontros consecutivos?
-- Ilhas de faltas seguidas: a diferenca entre a posicao do registro na oficina e a
-- posicao entre as faltas e constante dentro de uma mesma sequencia.
WITH ordenado AS (
    SELECT f.*,
           ROW_NUMBER() OVER (PARTITION BY id_participante, id_oficina ORDER BY data_encontro) AS pos,
           ROW_NUMBER() OVER (PARTITION BY id_participante, id_oficina, presenca ORDER BY data_encontro) AS pos_presenca
      FROM frequencia f
), sequencia AS (
    SELECT id_participante, id_oficina, MIN(data_encontro) AS primeira_falta,
           MAX(data_encontro) AS ultima_falta, COUNT(*) AS faltas_seguidas
      FROM ordenado
     WHERE presenca = 'falta'
     GROUP BY id_participante, id_oficina, pos - pos_presenca
    HAVING COUNT(*) >= 3
)
SELECT s.id_participante, pa.nome AS participante, s.id_oficina, o.nome AS oficina,
       s.primeira_falta, s.ultima_falta, s.faltas_seguidas
  FROM sequencia s
  JOIN participante pa ON pa.id_participante = s.id_participante
  JOIN oficina o ON o.id_oficina = s.id_oficina
 ORDER BY s.ultima_falta DESC, s.id_participante;

-- [PN-04] Quantas familias ativas ha em cada bairro?
SELECT COALESCE(bairro, '(bairro nao informado)') AS bairro,
       COUNT(*) AS familias_ativas
  FROM familia
 WHERE situacao = 'ativo'
 GROUP BY bairro
 ORDER BY familias_ativas DESC, bairro;

-- [PN-05] Qual o historico completo de atendimento de um participante?
-- Troque o codigo em "alvo" para consultar outro participante.
WITH alvo AS (SELECT 'P186'::VARCHAR AS id)
SELECT f.data_encontro AS data, 'oficina' AS tipo, o.nome AS descricao,
       f.presenca AS situacao, COALESCE(pr.nome, '(nao informado)') AS registrado_por
  FROM frequencia f
  JOIN alvo a ON a.id = f.id_participante
  JOIN oficina o ON o.id_oficina = f.id_oficina
  LEFT JOIN profissional pr ON pr.id_profissional = f.id_profissional
UNION ALL
SELECT e.data_encaminhamento, 'encaminhamento', e.servico || COALESCE(' - ' || e.orgao, ''),
       COALESCE(e.situacao, '(nao informado)'), '-'
  FROM encaminhamento e
  JOIN alvo a ON a.id = e.id_participante
 ORDER BY data, tipo;

-- [PN-06] Quais oficinas operam com menos de 60% das vagas ocupadas?
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim),
ocupacao AS (
    SELECT o.id_oficina, o.nome, o.vagas,
           COUNT(DISTINCT f.id_participante) AS participantes_no_periodo
      FROM oficina o
      CROSS JOIN periodo p
      LEFT JOIN frequencia f ON f.id_oficina = o.id_oficina
                            AND f.data_encontro BETWEEN p.inicio AND p.fim
     GROUP BY o.id_oficina, o.nome, o.vagas
)
SELECT id_oficina, nome AS oficina, vagas, participantes_no_periodo,
       ROUND(100.0 * participantes_no_periodo / vagas, 1) AS ocupacao_pct
  FROM ocupacao
 WHERE participantes_no_periodo < 0.6 * vagas
 ORDER BY ocupacao_pct, id_oficina;

-- [PN-07] Quantos encaminhamentos foram feitos por orgao e em que situacao estao?
SELECT COALESCE(orgao, '(orgao nao informado)') AS orgao,
       COALESCE(situacao, '(situacao nao informada)') AS situacao,
       COUNT(*) AS encaminhamentos
  FROM encaminhamento
 GROUP BY orgao, situacao
 ORDER BY orgao, encaminhamentos DESC;

-- [PN-08] Qual o valor estimado das doacoes recebidas por tipo, no periodo?
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT d.tipo,
       COUNT(*) AS doacoes,
       COUNT(d.valor_estimado) AS com_valor_informado,
       COALESCE(SUM(d.valor_estimado), 0) AS valor_estimado_total
  FROM doacao d, periodo p
 WHERE d.data_doacao BETWEEN p.inicio AND p.fim
 GROUP BY d.tipo
 ORDER BY valor_estimado_total DESC;

-- [PN-09] Quais participantes estao sem registro de frequencia ha mais de 30 dias?
-- Data de referencia: o fim do periodo. Entram os participantes ativos.
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim),
ultimo AS (
    SELECT id_participante, MAX(data_encontro) AS ultimo_registro
      FROM frequencia
     GROUP BY id_participante
)
SELECT pa.id_participante, pa.nome AS participante, u.ultimo_registro,
       CASE WHEN u.ultimo_registro IS NULL THEN NULL
            ELSE p.fim - u.ultimo_registro END AS dias_sem_registro
  FROM participante pa
  CROSS JOIN periodo p
  LEFT JOIN ultimo u ON u.id_participante = pa.id_participante
 WHERE pa.situacao = 'ativo'
   AND (u.ultimo_registro IS NULL OR u.ultimo_registro < p.fim - 30)
 ORDER BY u.ultimo_registro NULLS FIRST, pa.id_participante;

-- [PN-10] Quantos atendimentos foram realizados em cada mes do trimestre?
-- Atendimento = registro com presenca 'presente'.
WITH periodo AS (SELECT DATE '2025-10-01' AS inicio, DATE '2025-12-31' AS fim)
SELECT TO_CHAR(f.data_encontro, 'YYYY-MM') AS mes,
       COUNT(*) AS atendimentos,
       COUNT(DISTINCT f.id_participante) AS participantes_distintos
  FROM frequencia f, periodo p
 WHERE f.presenca = 'presente'
   AND f.data_encontro BETWEEN p.inicio AND p.fim
 GROUP BY TO_CHAR(f.data_encontro, 'YYYY-MM')
 ORDER BY mes;
