-- =============================================================================
-- 04 - TESTES DE ACEITACAO AO VIVO (banca) - o banco recusa o dado errado
-- Projeto Integrador 2026/2 - SIRCA - Instituto Semear - Equipe A
-- =============================================================================
-- Cada teste tenta gravar um dado que viola uma regra. O resultado esperado e
-- ERRO. Nenhum teste altera a base: os que mexem em mais de uma tabela rodam
-- dentro de BEGIN ... ROLLBACK.
--
-- Executar com:  psql -U semear -d semear -f banco/04_testes_de_aceitacao.sql
-- =============================================================================

-- [T1 - RF-07] Presenca de participante inexistente (criterio de aceitacao da banca)
INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)
VALUES ('P999', 'OF01', DATE '2025-10-06', 'presente', 'PR01');

-- [T2 - RF-07] Presenca em oficina inexistente
INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)
VALUES ('P002', 'OF13', DATE '2025-10-06', 'presente', 'PR01');

-- [T3 - RN-01] Marca de presenca fora das tres permitidas
INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)
VALUES ('P002', 'OF01', DATE '2025-10-06', 'x', 'PR01');

-- [T4 - RN-03] Segundo registro do mesmo participante, na mesma oficina e data
INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)
SELECT id_participante, id_oficina, data_encontro, 'falta', 'PR01'
  FROM frequencia ORDER BY id_frequencia LIMIT 1;

-- [T5 - RN-04] Participante desligado nao recebe frequencia depois do desligamento
BEGIN;
UPDATE participante SET situacao = 'desligado', data_desligamento = DATE '2025-11-01'
 WHERE id_participante = 'P002';
INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)
VALUES ('P002', 'OF01', DATE '2025-11-03', 'presente', 'PR01');
ROLLBACK;

-- [T6 - RF-10] Lancamento novo sem informar quem lancou
INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca)
VALUES ('P002', 'OF01', DATE '2025-10-06', 'presente');

-- [T7 - RN-02] Participante sem familia
INSERT INTO participante (id_participante, nome, id_familia, situacao)
VALUES ('P300', 'Teste Sem Familia', NULL, 'ativo');

-- [T8 - controle] Lancamento correto: deve ENTRAR, com quem lancou e quando (RF-01 e RF-10)
BEGIN;
INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)
VALUES ('P002', 'OF01', DATE '2025-12-22', 'presente', 'PR01');
SELECT f.id_participante, f.id_oficina, f.data_encontro, f.presenca, p.nome AS lancado_por,
       f.registrado_em IS NOT NULL AS tem_data_hora
  FROM frequencia f JOIN profissional p ON p.id_profissional = f.id_profissional
 WHERE f.id_participante = 'P002' AND f.data_encontro = DATE '2025-12-22';
ROLLBACK;
