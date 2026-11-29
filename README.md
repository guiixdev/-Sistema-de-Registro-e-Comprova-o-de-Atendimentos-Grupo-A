# SIRCA — Sistema de Registro e Comprovação de Atendimentos

Projeto Integrador 2026/2 — Engenharia de Software, modalidade semipresencial — UniEVANGÉLICA, Campus Ceres.
Organização do caso: **Instituto Semear** (caso de ensino; base sintética).

**Equipe A (Turma A):** Matheus Batista Fernandes, Gabriel Gonçalves de Souza, Luiz Henrique Rodrigues de Souza e
Guilherme Henrique Ferreira da Cruz.

O SIRCA tem quatro peças que descrevem o mesmo domínio:

| Peça | Disciplina | Onde está |
|---|---|---|
| Especificação de requisitos, regras, modelos UML e BPMN | M107 | `documentos/ciclo-3/` e `documentos/ciclo-3/modelos/` |
| Banco PostgreSQL na 3FN, carga, PN-01 a PN-10, testes ao vivo | M109 | `banco/` e `componente/src/tratamento.py` |
| Componente de organização e recuperação, com testes e medição | M108 | `componente/` |
| Estudo quantitativo e econômico | M110 | `documentos/ciclo-3/E3.5_estudo_quantitativo_e_economico.xlsx` |

O pacote entregue no AVA está em `entregas/ES2026-2_CERES_EQUIPE-A_CICLO-3.pdf`.

## A base do caso não está neste repositório

O Edital proíbe publicar a base do Instituto Semear em repositório aberto, mesmo sendo sintética. Os arquivos de
`dados/brutos/` e as saídas de `dados/tratados/` estão no `.gitignore`. Para rodar, copie para `dados/brutos/` os três
arquivos do material inicial (pasta 04 — Base de Dados do Caso):

- `Instituto_Semear_planilhas_operacionais_2024-2026.xlsx`
- `frequencia_export_sistema_antigo.csv`
- `doacoes_2026.csv`

## Como rodar (na raiz do repositório)

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python componente/src/tratamento.py  # brutos -> dados/tratados + relatório de carga e rejeições
python componente/src/qualidade.py   # indicadores de qualidade antes e depois

# banco (PostgreSQL 16 — ver ambiente/INSTALACAO.md)
psql -U semear -d semear -f banco/01_criar_tabelas.sql
psql -U semear -d semear -f banco/02_carregar_dados.sql
psql -U semear -d semear -f banco/03_consultas_de_negocio.sql
psql -U semear -d semear -f banco/04_testes_de_aceitacao.sql
psql -U semear -d semear -f banco/05_resumo_trimestral.sql

# componente
pytest -q componente/testes
python componente/src/main.py
python componente/medicao/executar_medicao.py
```

## Rastreabilidade resumida

| Requisito | Banco | Componente |
|---|---|---|
| RF-01 Registrar presença | `frequencia` (FK, UNIQUE, CHECK) | `sessao.py` |
| RF-02 Desfazer e refazer | — | `sessao.py` (duas pilhas) |
| RF-03 Fila da assistente social (RN-06) | — | `fila_atendimento.py` (duas filas) |
| RF-04 Busca por código | — | `indice.py` (dicionário) |
| RF-05 Busca por nome, ordenada | — | `busca.py` (busca binária) |
| RF-06 Banco na 3FN | `01_criar_tabelas.sql` | — |
| RF-07 Recusar participante ou oficina inexistente | chaves estrangeiras; teste T1 e T2 | — |
| RF-08 PN-01 a PN-10 | `03_consultas_de_negocio.sql` | `consultas.py` |
| RF-09 Resumo trimestral com RN-05 | `05_resumo_trimestral.sql` | `consultas.resumo_trimestral` |
| RF-10 Quem lançou e quando | `id_profissional`, `registrado_em` | — |
| RNF-01 Carga sem descarte silencioso | — | `tratamento.py` → `relatorio_carga.txt` |
| RNF-02 Código mais rápido que sequencial | — | `medicao/` (gráfico de escala) |
| RNF-03 Base fora do repositório público | `.gitignore` | — |

O uso de ferramenta de inteligência artificial está declarado na parte 14 do PDF da entrega.
