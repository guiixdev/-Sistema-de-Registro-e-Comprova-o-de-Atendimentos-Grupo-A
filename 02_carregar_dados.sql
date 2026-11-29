-- =============================================================================
-- 02 - CARGA DOS DADOS TRATADOS (PostgreSQL 16, via psql)
-- Projeto Integrador 2026/2 - SIRCA - Instituto Semear - Equipe A
-- =============================================================================
-- A carga e feita a partir de dados/tratados/, NUNCA dos arquivos brutos.
--   1. python componente/src/tratamento.py   (brutos -> tratados + rejeicoes)
--   2. psql -U semear -d semear -f banco/01_criar_tabelas.sql
--   3. psql -U semear -d semear -f banco/02_carregar_dados.sql   (rodar na raiz do repositorio)
-- O que ficou de fora esta em dados/tratados/rejeicoes.csv, com a regra violada,
-- e o resumo em dados/tratados/relatorio_carga.txt (RNF-01).
-- =============================================================================

\copy profissional (id_profissional, nome, funcao) FROM 'dados/tratados/profissional.csv' WITH (FORMAT csv, HEADER true)
\copy familia (id_familia, responsavel, nascimento_responsavel, endereco, bairro, telefone, n_dependentes, renda_familiar, data_cadastro, situacao) FROM 'dados/tratados/familia.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy participante (id_participante, nome, id_familia, nascimento, escola, turma, data_entrada, situacao, data_desligamento) FROM 'dados/tratados/participante.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy oficina (id_oficina, nome, id_profissional, dia_semana, hora_inicio, hora_fim, sala, vagas, data_inicio, data_fim) FROM 'dados/tratados/oficina.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional, origem) FROM 'dados/tratados/frequencia.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy doacao (data_doacao, doador, tipo, item, quantidade, unidade, destino, valor_estimado, origem_arquivo) FROM 'dados/tratados/doacao.csv' WITH (FORMAT csv, HEADER true, NULL '')
\copy encaminhamento (data_encaminhamento, id_participante, servico, orgao, situacao, retorno) FROM 'dados/tratados/encaminhamento.csv' WITH (FORMAT csv, HEADER true, NULL '')

-- =============================================================================
-- CONFERENCIA DOS VOLUMES (devem bater com dados/tratados/relatorio_carga.txt)
-- =============================================================================
SELECT 'familia' AS tabela, COUNT(*) AS linhas FROM familia
UNION ALL SELECT 'participante', COUNT(*) FROM participante
UNION ALL SELECT 'oficina', COUNT(*) FROM oficina
UNION ALL SELECT 'profissional', COUNT(*) FROM profissional
UNION ALL SELECT 'frequencia', COUNT(*) FROM frequencia
UNION ALL SELECT 'doacao', COUNT(*) FROM doacao
UNION ALL SELECT 'encaminhamento', COUNT(*) FROM encaminhamento;

-- =============================================================================
-- VERIFICACOES OBRIGATORIAS APOS A CARGA - todas devem retornar ZERO linhas
-- =============================================================================

-- 1. Participante apontando para familia inexistente
SELECT p.* FROM participante p
  LEFT JOIN familia f ON f.id_familia = p.id_familia
 WHERE f.id_familia IS NULL;

-- 2. Frequencia apontando para oficina inexistente
SELECT fr.* FROM frequencia fr
  LEFT JOIN oficina o ON o.id_oficina = fr.id_oficina
 WHERE o.id_oficina IS NULL;

-- 3. Presenca fora do dominio definido (RN-01)
SELECT DISTINCT presenca FROM frequencia
 WHERE presenca NOT IN ('presente', 'falta', 'justificada');

-- 4. Datas fora do intervalo plausivel do projeto
SELECT * FROM frequencia
 WHERE data_encontro < DATE '2024-01-01' OR data_encontro > CURRENT_DATE;

-- 5. Duplicidade de participante na mesma oficina e data (RN-03)
SELECT id_participante, id_oficina, data_encontro, COUNT(*)
  FROM frequencia GROUP BY 1, 2, 3 HAVING COUNT(*) > 1;
