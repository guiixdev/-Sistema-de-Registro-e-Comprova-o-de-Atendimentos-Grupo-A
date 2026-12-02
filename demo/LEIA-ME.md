# Demonstração da banca

Mostra, em sequência e com um comando só, os seis critérios de aceitação do Edital.

## Como abrir

| Computador | Como rodar |
|---|---|
| Mac | dois cliques em `demo/rodar_demo.command` (na primeira vez, se o Mac bloquear: botão direito → Abrir → Abrir) |
| Windows | dois cliques em `demo\rodar_demo.bat` |
| Qualquer um | na raiz do repositório: `python demo/demo_banca.py` |

Opções: `--gravado` força as saídas gravadas (também em `banca.py`); `--preparar` roda o tratamento e cria/carrega o banco no PostgreSQL antes de começar.

## O que aparece

Um menu com oito itens. **Enter** roda tudo em sequência; **1 a 8** vai direto a um item (útil quando a banca pede para repetir algo); **q** sai.
Cada tela traz uma caixa **"O que estamos mostrando"** (o que o passo faz e por quê) e outra **"Como ler o resultado"**.
Dentro de cada item: Enter avança, `p` pula para o próximo, `q` volta ao menu. Nas perguntas de negócio, `s` mostra o SQL da pergunta.
Na busca, dá para digitar outro código (ex.: `P050`) ou o começo de um nome que a banca pedir.

| Item | Critério do Edital | Quem apresenta | O que o script faz |
|---|---|---|---|
| 1 | 3. Relatório de carga com rejeições por regra | Luiz | roda `componente/src/tratamento.py` e confere no banco as linhas carregadas |
| 2 | 2. Banco recusa participante inexistente | Luiz | tenta inserir presença do P999; depois roda `banco/04` (T1 a T8) |
| 3 | 1. Dez perguntas por consulta escrita | Gabriel | roda cada bloco de `banco/03` (PN-01 a PN-10) |
| 4 | 5. Critério da RN-05 no relatório trimestral | Gabriel | roda `banco/05` |
| 5 | 4. Busca por código e por nome, com gráfico | Guilherme | usa o componente (índice e busca binária) e abre `grafico_escala.png` |
| 6 | 6. Estudo econômico com fórmulas | Guilherme | mostra os números e abre a planilha E3.5 |
| 7 | Testes automáticos | Guilherme e Luiz | roda os 64 testes do componente (pytest) e os 8 do banco (`banco/04`) |
| 8 | Teste ao vivo | Matheus | quem apresenta digita participante, oficina e marca; o banco aceita ou recusa e o motivo aparece em português. Roda entre `BEGIN` e `ROLLBACK`: nada fica gravado |

Teste ao vivo, sugestões: `P002`, `OF01`, `presente` → aceito; `P999` → recusado (participante não existe, RF-07); marca `x` → recusado (RN-01).

Versão resumida, uma linha por critério: `python demo/banca.py`. Lista de todos os testes, com o que cada um confere: `demo/TESTES_DA_APRESENTACAO.pdf`.

## De onde vem o banco

O script tenta, nesta ordem, e diz na tela qual modo está usando:

1. **PostgreSQL pelo `psql`** (o do repositório inicial: `localhost:5432`, banco, usuário e senha `semear`, ou as variáveis `PGHOST`, `PGPORT`, `PGUSER`, `PGDATABASE`, `PGPASSWORD`);
2. **o mesmo banco no container `semear-db`** (`docker compose up -d` em `ambiente/`);
3. **PostgreSQL 16 embutido** (`demo/motor`): precisa só do Node.js; o atalho roda `npm install` na primeira vez. Ele cria as tabelas com `banco/01_criar_tabelas.sql` e carrega `dados/tratados` na hora;
4. **gravado**: as saídas reais guardadas em `demo/saidas_gravadas/`, para o caso de nada acima funcionar.

Os modos 1 a 3 precisam da base tratada em `dados/tratados/`. A base do caso não fica no GitHub (o repositório é público); para gerar, copie os três arquivos da base para `dados/brutos/` e rode `python componente/src/tratamento.py`. Em um clone novo, sem a base, a demonstração roda no modo gravado.

Nos modos 3 e 4, colunas com nome de pessoa não aparecem e quem lançou aparece pelo código (PR01…), como nos documentos (RNF-03).

`demo/saidas_gravadas/` foi gerado na mesma execução usada nos documentos do Ciclo 3 (26/11/2026).
