# Componente de organização e consulta (M108)

Programa de linha de comando em Python que lê a base tratada (`dados/tratados/*.csv`), localiza
participantes por código e por nome, mantém a fila da assistente social, controla a sessão de
lançamento de presença com desfazer/refazer e responde às dez perguntas de negócio. Não acessa o
banco: usa os mesmos CSV que são carregados no PostgreSQL e os mesmos critérios de
`banco/03_consultas_de_negocio.sql`.

Feito com funções, listas, dicionários e os TADs da disciplina (`Pilha` e `Fila`, em `src/estruturas.py`).

## Como rodar

Todos os comandos partem da raiz do repositório.

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install openpyxl pytest matplotlib

python componente/src/tratamento.py              # brutos -> dados/tratados (só se precisar regerar)
pytest -q componente/testes                      # testes
python componente/src/main.py                    # menu
python componente/medicao/executar_medicao.py    # medição completa e gráficos (~30 s)
```

Menu (`main.py`):

| Opção | O que faz |
|---|---|
| 1 | Roda o tratamento e mostra o relatório de carga |
| 2 | Mostra `dados/tratados/relatorio_carga.txt` (lidos, carregados e rejeitados por regra) |
| 3 | Busca participante: código (`P022`) vai ao índice; nome ou início do nome (`cecilia n`) vai à busca binária. Mostra o tempo em ms |
| 4 | Histórico de um participante (PN-05) |
| 5 | Mede as quatro buscas na base real (30 repetições) |
| 6 | Fila da assistente social: chegada, chamar o próximo, ver a fila |
| 7 | Sessão de lançamento de presença: lançar, desfazer, refazer, ver |
| 8 | Resumo trimestral com o critério da RN-05 |
| 9 | Perguntas PN-01 a PN-10 (uma ou todas) |

A medição grava em `componente/medicao/resultados/`: `medicoes.csv`, `resultados.json`, `resumo.txt`,
`grafico_escala.png` e `grafico_codigo_x_nome.png`. As bases de 1.000 a 100.000 registros usadas
ali são ampliações sintéticas da base real (código `P000001...`, nome real + número), feitas só
para medir escala.

## Requisito, arquivo e teste

| Requisito | Onde está | Teste |
|---|---|---|
| RF-02 desfazer e refazer o último lançamento | `src/sessao.py` (duas `Pilha`) | `testes/test_sessao.py`, `testes/test_estruturas.py` |
| RF-03 fila por ordem de chegada | `src/fila_atendimento.py` (duas `Fila`) | `testes/test_fila_atendimento.py`, `testes/test_estruturas.py` |
| RN-06 prioridade legal sem quebrar a ordem do grupo | `src/fila_atendimento.py` | `testes/test_fila_atendimento.py` |
| RF-04 localizar pelo código sem varrer a base | `src/indice.py` (dicionário) | `testes/test_indice.py` |
| RF-05 localizar pelo nome, busca ordenada, tempo medido | `src/busca.py`; tempo em `src/main.py` (opção 3) | `testes/test_busca.py`, `testes/test_busca_nome.py` |
| RNF-02 diferença de tempo medida e em gráfico | `medicao/executar_medicao.py` | resultados em `medicao/resultados/` |
| PN-01 a PN-10 respondidas por consulta escrita | `src/consultas.py` | `testes/test_consultas.py` |
| RF-09 / RN-05 resumo com o critério declarado | `src/consultas.py` (`resumo_trimestral`) | `testes/test_consultas.py` |
| RN-01 e RNF-01 equivalência das marcas e relatório de carga | `src/carregador.py`, `src/tratamento.py` | `testes/test_carregador.py` |
