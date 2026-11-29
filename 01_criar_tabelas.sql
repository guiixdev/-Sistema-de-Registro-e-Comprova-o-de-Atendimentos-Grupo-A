-- =============================================================================
-- 01 - CRIACAO DAS TABELAS (PostgreSQL 16)
-- Projeto Integrador 2026/2 - SIRCA - Instituto Semear - Equipe A
-- =============================================================================
-- Modelo logico na 3a forma normal (RF-06). Convencoes do repositorio inicial:
-- nomes em minusculas, sem acento, no singular; toda tabela com chave primaria
-- explicita; todo relacionamento com chave estrangeira; NOT NULL nos campos
-- obrigatorios; CHECK nos dominios fechados.
--
-- Executar com:  psql -U semear -d semear -f banco/01_criar_tabelas.sql
-- =============================================================================

DROP TABLE IF EXISTS encaminhamento, doacao, frequencia, oficina, participante, familia, profissional CASCADE;
DROP FUNCTION IF EXISTS fn_rn04_participante_desligado() CASCADE;

-- Quem conduz oficina ou lanca presenca (RF-10). Antes o nome era digitado a
-- mao em cada linha ('Neusa', 'NEUSA', 'Prof. Neusa Batista').
CREATE TABLE profissional (
    id_profissional VARCHAR(5)   NOT NULL,
    nome            VARCHAR(120) NOT NULL,
    funcao          VARCHAR(30)  NOT NULL,
    CONSTRAINT pk_profissional PRIMARY KEY (id_profissional),
    CONSTRAINT uq_profissional_nome UNIQUE (nome),
    CONSTRAINT ck_profissional_funcao CHECK (funcao IN ('professor', 'educador social', 'coordenacao',
                                                        'assistente social', 'auxiliar administrativo'))
);

CREATE TABLE familia (
    id_familia             VARCHAR(5)    NOT NULL,
    responsavel            VARCHAR(120)  NOT NULL,
    nascimento_responsavel DATE,
    endereco               VARCHAR(150),
    bairro                 VARCHAR(60),            -- vazio quando a base dizia NAO INFORMADO, ?? ou traco
    telefone               VARCHAR(20),
    n_dependentes          INTEGER,
    renda_familiar         NUMERIC(10,2),
    data_cadastro          DATE,
    situacao               VARCHAR(10)   NOT NULL,
    CONSTRAINT pk_familia PRIMARY KEY (id_familia),
    CONSTRAINT ck_familia_situacao CHECK (situacao IN ('ativo', 'inativo', 'desligado')),
    CONSTRAINT ck_familia_dependentes CHECK (n_dependentes IS NULL OR n_dependentes >= 0),
    CONSTRAINT ck_familia_renda CHECK (renda_familiar IS NULL OR renda_familiar >= 0)
);

-- RN-02: um participante pertence a exatamente uma familia (FK NOT NULL).
-- RN-04: data_desligamento marca a partir de quando nao recebe frequencia.
CREATE TABLE participante (
    id_participante   VARCHAR(5)   NOT NULL,
    nome              VARCHAR(120) NOT NULL,
    id_familia        VARCHAR(5)   NOT NULL,
    nascimento        DATE,
    escola            VARCHAR(80),
    turma             VARCHAR(30),
    data_entrada      DATE,
    situacao          VARCHAR(12)  NOT NULL,
    data_desligamento DATE,
    CONSTRAINT pk_participante PRIMARY KEY (id_participante),
    CONSTRAINT fk_participante_familia FOREIGN KEY (id_familia) REFERENCES familia (id_familia),
    CONSTRAINT ck_participante_situacao CHECK (situacao IN ('ativo', 'desligado', 'transferido')),
    CONSTRAINT ck_participante_desligamento CHECK (data_desligamento IS NULL OR situacao <> 'ativo')
);

-- O oficineiro virou chave estrangeira: no modelo do repositorio inicial ele era
-- texto, e o mesmo nome se repetia em varias oficinas (dependencia transitiva).
CREATE TABLE oficina (
    id_oficina      VARCHAR(10)  NOT NULL,
    nome            VARCHAR(120) NOT NULL,
    id_profissional VARCHAR(5)   NOT NULL,
    dia_semana      VARCHAR(10)  NOT NULL,
    hora_inicio     TIME,
    hora_fim        TIME,
    sala            VARCHAR(40),
    vagas           INTEGER      NOT NULL,
    data_inicio     DATE,
    data_fim        DATE,
    CONSTRAINT pk_oficina PRIMARY KEY (id_oficina),
    CONSTRAINT uq_oficina_nome UNIQUE (nome),
    CONSTRAINT fk_oficina_profissional FOREIGN KEY (id_profissional) REFERENCES profissional (id_profissional),
    CONSTRAINT ck_oficina_dia CHECK (dia_semana IN ('segunda', 'terca', 'quarta', 'quinta', 'sexta')),
    CONSTRAINT ck_oficina_vagas CHECK (vagas > 0),
    CONSTRAINT ck_oficina_horario CHECK (hora_fim IS NULL OR hora_inicio IS NULL OR hora_fim > hora_inicio),
    CONSTRAINT ck_oficina_periodo CHECK (data_fim IS NULL OR data_inicio IS NULL OR data_fim >= data_inicio)
);

-- Frequencia: chave natural (participante, oficina, data) declarada como UNIQUE
-- (RN-03); a chave primaria e um numero sequencial para facilitar correcoes.
CREATE TABLE frequencia (
    id_frequencia   INTEGER      GENERATED ALWAYS AS IDENTITY,
    id_participante VARCHAR(5)   NOT NULL,
    id_oficina      VARCHAR(10)  NOT NULL,
    data_encontro   DATE         NOT NULL,
    presenca        VARCHAR(11)  NOT NULL,
    id_profissional VARCHAR(5),                       -- quem lancou (RF-10)
    registrado_em   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,  -- quando lancou (RF-10)
    origem          VARCHAR(15)  NOT NULL DEFAULT 'lancamento',
    CONSTRAINT pk_frequencia PRIMARY KEY (id_frequencia),
    CONSTRAINT fk_frequencia_participante FOREIGN KEY (id_participante) REFERENCES participante (id_participante),
    CONSTRAINT fk_frequencia_oficina FOREIGN KEY (id_oficina) REFERENCES oficina (id_oficina),
    CONSTRAINT fk_frequencia_profissional FOREIGN KEY (id_profissional) REFERENCES profissional (id_profissional),
    CONSTRAINT uq_frequencia_participante_oficina_data UNIQUE (id_participante, id_oficina, data_encontro),
    CONSTRAINT ck_frequencia_presenca CHECK (presenca IN ('presente', 'falta', 'justificada')),
    CONSTRAINT ck_frequencia_origem CHECK (origem IN ('carga_inicial', 'lancamento')),
    -- Na carga dos cadernos antigos, quem lancou pode estar em branco. Lancamento novo, nunca.
    CONSTRAINT ck_frequencia_quem_lancou CHECK (origem = 'carga_inicial' OR id_profissional IS NOT NULL)
);

CREATE TABLE doacao (
    id_doacao      INTEGER       GENERATED ALWAYS AS IDENTITY,
    data_doacao    DATE          NOT NULL,
    doador         VARCHAR(120)  NOT NULL,
    tipo           VARCHAR(20)   NOT NULL,
    item           VARCHAR(80),
    quantidade     NUMERIC(10,2),
    unidade        VARCHAR(10),
    destino        VARCHAR(60),
    valor_estimado NUMERIC(10,2),
    origem_arquivo VARCHAR(10)   NOT NULL,
    CONSTRAINT pk_doacao PRIMARY KEY (id_doacao),
    CONSTRAINT ck_doacao_tipo CHECK (tipo IN ('Alimento', 'Higiene', 'Brinquedo', 'Material escolar',
                                             'Vestuário', 'Dinheiro', 'Móvel')),
    CONSTRAINT ck_doacao_valor CHECK (valor_estimado IS NULL OR valor_estimado >= 0),
    CONSTRAINT ck_doacao_origem CHECK (origem_arquivo IN ('planilha', 'csv_2026'))
);

CREATE TABLE encaminhamento (
    id_encaminhamento   INTEGER      GENERATED ALWAYS AS IDENTITY,
    data_encaminhamento DATE         NOT NULL,
    id_participante     VARCHAR(5)   NOT NULL,
    servico             VARCHAR(60)  NOT NULL,
    orgao               VARCHAR(60),
    situacao            VARCHAR(12),
    retorno             VARCHAR(15),
    CONSTRAINT pk_encaminhamento PRIMARY KEY (id_encaminhamento),
    CONSTRAINT fk_encaminhamento_participante FOREIGN KEY (id_participante) REFERENCES participante (id_participante),
    CONSTRAINT ck_encaminhamento_situacao CHECK (situacao IS NULL OR situacao IN ('encaminhado', 'aguardando',
                                                                                  'atendido', 'sem retorno')),
    CONSTRAINT ck_encaminhamento_retorno CHECK (retorno IS NULL OR retorno IN ('sim', 'nao', 'parcial', 'ligar de novo'))
);

-- RN-04: participante desligado nao recebe frequencia a partir do desligamento.
CREATE FUNCTION fn_rn04_participante_desligado() RETURNS trigger AS $$
DECLARE
    desligado_em DATE;
BEGIN
    SELECT data_desligamento INTO desligado_em
      FROM participante WHERE id_participante = NEW.id_participante;
    IF desligado_em IS NOT NULL AND NEW.data_encontro >= desligado_em THEN
        RAISE EXCEPTION 'RN-04: participante % desligado em %, nao recebe frequencia em %',
            NEW.id_participante, desligado_em, NEW.data_encontro;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_frequencia_rn04
    BEFORE INSERT OR UPDATE ON frequencia
    FOR EACH ROW EXECUTE FUNCTION fn_rn04_participante_desligado();

-- Indices: criados depois de medir as consultas sem eles (ver documentos/ciclo-3).
CREATE INDEX ix_frequencia_participante ON frequencia (id_participante);
CREATE INDEX ix_frequencia_oficina_data ON frequencia (id_oficina, data_encontro);
CREATE INDEX ix_encaminhamento_participante ON encaminhamento (id_participante);
