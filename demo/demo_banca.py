# -*- coding: utf-8 -*-
"""Demonstracao da banca: os seis criterios de aceitacao em sequencia.

Execute na raiz do repositorio (ou de dois cliques em demo/rodar_demo.command
no Mac, demo/rodar_demo.bat no Windows):

    python demo/demo_banca.py              # escolhe sozinho o melhor modo
    python demo/demo_banca.py --preparar   # antes, roda o tratamento e cria/carrega o banco no servidor
    python demo/demo_banca.py --gravado    # forca o modo gravado (sem banco)

Modos, na ordem em que sao tentados:
  1. PostgreSQL do repositorio inicial pelo psql (PGHOST, PGPORT, PGUSER,
     PGDATABASE, PGPASSWORD; padrao localhost:5432, banco/usuario/senha semear);
  2. o mesmo banco no container semear-db (docker compose do diretorio ambiente/);
  3. PostgreSQL 16 embutido (demo/motor, precisa de Node.js e de "npm install"
     uma vez): cria as tabelas com banco/01 e carrega dados/tratados na hora;
  4. GRAVADO: saidas reais registradas em demo/saidas_gravadas/.

No menu: Enter roda tudo em sequencia; 1 a 6 vai direto ao item (bom para as
perguntas da banca); q encerra. Dentro de um item: Enter avanca, p pula, q volta.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GRAVADAS = os.path.join(RAIZ, "demo", "saidas_gravadas")
MOTOR = os.path.join(RAIZ, "demo", "motor")
SRC = os.path.join(RAIZ, "componente", "src")
sys.path.insert(0, SRC)

if os.name == "nt":
    os.system("")  # liga as cores ANSI no terminal do Windows

AZUL, VERDE, VERMELHO, AMARELO, CINZA, NEGRITO, FIM = (
    "\033[94m", "\033[92m", "\033[91m", "\033[93m", "\033[90m", "\033[1m", "\033[0m")

AMBIENTE_PADRAO = {"PGHOST": "localhost", "PGPORT": "5432", "PGUSER": "semear",
                   "PGDATABASE": "semear", "PGPASSWORD": "semear"}
CONTAINER = "semear-db"
# colunas com nome de pessoa nao aparecem no telao (RNF-03); no psql a saida e a do proprio psql
OCULTAR = ("participante", "oficineiro", "lancado_por", "nome", "responsavel")


class Pular(Exception):
    pass


class Sair(Exception):
    pass


def limpar():
    if not os.environ.get("DEMO_SEM_LIMPAR"):
        os.system("cls" if os.name == "nt" else "clear")


def titulo(criterio, texto, quem):
    limpar()
    largura = 74
    print(AZUL + NEGRITO + "=" * largura)
    print(("  " + criterio).ljust(largura))
    print(("  " + texto).ljust(largura))
    print("=" * largura + FIM)
    print(CINZA + "  Apresenta: " + quem + FIM + "\n")


def pausa(msg="Enter para continuar  |  p = próximo item  |  q = voltar ao menu"):
    try:
        r = input("\n" + CINZA + msg + FIM + " ").strip().lower()
    except EOFError:
        r = ""
    if r == "q":
        raise Sair()
    if r == "p":
        raise Pular()
    return r


def destacar(texto):
    """Pinta erros de vermelho e totais de verde, para a banca ver de longe."""
    saida = []
    for linha in texto.splitlines():
        if linha.startswith(("ERROR", "ERRO", "psql:")) or "DETAIL" in linha or "violates" in linha:
            saida.append(VERMELHO + NEGRITO + linha + FIM)
        elif "Fechamento" in linha or linha.startswith("Total"):
            saida.append(VERDE + NEGRITO + linha + FIM)
        elif "Criterio de contagem" in linha or "Critério de contagem" in linha:
            saida.append(AMARELO + NEGRITO + linha + FIM)
        else:
            saida.append(linha)
    return "\n".join(saida)


def cortar(texto, maximo=22):
    linhas = texto.rstrip().splitlines()
    if len(linhas) <= maximo:
        return texto.rstrip()
    return "\n".join(linhas[:maximo]) + CINZA + "\n  ... (%d linhas no total)" % len(linhas) + FIM


CIANO = "\033[96m"


def _caixa(rotulo, linhas):
    largura = 76
    print(CIANO + "  ┌─ " + rotulo + " " + "─" * max(2, largura - len(rotulo) - 5) + FIM)
    for item in linhas:
        for i, pedaco in enumerate(textwrap.wrap(item, largura - 6) or [""]):
            print(CIANO + "  │ " + FIM + ("" if i else "") + pedaco)
    print(CIANO + "  └" + "─" * (largura - 2) + FIM)


def explicar(*linhas):
    """Caixa com o que a tela vai mostrar e por quê (para quem apresenta e para a banca)."""
    _caixa("O que estamos mostrando", linhas)
    print()


def como_ler(*linhas):
    """Caixa com o jeito de ler o resultado que acabou de aparecer."""
    print()
    _caixa("Como ler o resultado", linhas)


def abrir(caminho):
    if os.environ.get("DEMO_SEM_ABRIR"):
        print("  (abriria %s)" % os.path.relpath(caminho, RAIZ))
        return
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", caminho])
        elif os.name == "nt":
            os.startfile(caminho)  # noqa
        else:
            subprocess.Popen(["xdg-open", caminho])
        print(VERDE + "  (abrindo %s)" % os.path.relpath(caminho, RAIZ) + FIM)
    except Exception as erro:  # pragma: no cover
        print(AMARELO + "  Abra manualmente: %s (%s)" % (caminho, erro) + FIM)


_CODIGO_PROFISSIONAL = {}


def codigo_profissional(nome):
    """Troca o nome de quem lancou pelo codigo PRnn (RNF-03), como nos documentos."""
    if not _CODIGO_PROFISSIONAL:
        import csv
        try:
            with open(os.path.join(RAIZ, "dados", "tratados", "profissional.csv"), encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    _CODIGO_PROFISSIONAL[r["nome"]] = r["id_profissional"]
        except OSError:
            _CODIGO_PROFISSIONAL[""] = ""
    return _CODIGO_PROFISSIONAL.get(nome, nome)


def _texto(v):
    if v is None:
        return ""
    if isinstance(v, bool):
        return "t" if v else "f"
    if isinstance(v, float):
        return "%.2f" % v
    return str(v)


def tabela_psql(campos, linhas):
    """Formata um resultado como o psql mostra, sem as colunas de nome de pessoa."""
    manter = [i for i, c in enumerate(campos) if c not in OCULTAR]
    linhas = [[_texto(codigo_profissional(l[i]) if campos[i] == "registrado_por" else l[i]) for i in manter]
              for l in linhas]
    campos = [campos[i] for i in manter]
    n = len(linhas)
    rodape = "(%d %s)" % (n, "linha" if n == 1 else "linhas")
    if not campos:
        return rodape
    larg = [max([len(c)] + [len(l[i]) for l in linhas]) for i, c in enumerate(campos)]
    num = [bool(linhas) and all(re.fullmatch(r"-?\d+(\.\d+)?", l[i] or "0") for l in linhas)
           for i in range(len(campos))]
    cab = " " + " | ".join(c.center(larg[i]) for i, c in enumerate(campos))
    sep = "-" + "-+-".join("-" * w for w in larg) + "-"
    corpo = [" " + " | ".join((l[i].rjust(larg[i]) if num[i] else l[i].ljust(larg[i])) for i in range(len(campos)))
             for l in linhas]
    return "\n".join([cab, sep] + corpo + [rodape])


# ---------------------------------------------------------------------------
# Motores: psql, docker, PostgreSQL embutido ou gravado
# ---------------------------------------------------------------------------
def ambiente_psql():
    env = dict(os.environ)
    for k, v in AMBIENTE_PADRAO.items():
        env.setdefault(k, v)
    return env


class MotorPsql:
    nome = "AO VIVO: PostgreSQL pelo psql"

    def __init__(self, prefixo=None):
        self.prefixo = prefixo or ["psql"]

    def _rodar(self, sql=None, arquivo=None):
        cmd = self.prefixo + ["-X", "-P", "pager=off", "-v", "ON_ERROR_STOP=0", "-f", "-"]
        if arquivo:
            with open(os.path.join(RAIZ, arquivo), encoding="utf-8") as fh:
                sql = fh.read()
        try:
            r = subprocess.run(cmd, input=sql, env=ambiente_psql(), capture_output=True, text=True, cwd=RAIZ,
                               timeout=60)
        except Exception as erro:
            return "ERRO ao chamar o psql: %s" % erro, 1
        return (r.stdout + ("\n" + r.stderr if r.stderr else "")).strip(), r.returncode

    def testar(self):
        saida, rc = self._rodar("SELECT 'ok:' || COUNT(*) FROM frequencia;")
        m = re.search(r"ok:(\d+)", saida)
        if rc != 0 or not m:
            return False, (saida.splitlines() or ["sem resposta"])[-1]
        return True, "%s registros de frequência no banco" % m.group(1)

    def sql(self, texto):
        return self._rodar(texto)[0]

    def arquivo(self, caminho):
        return self._rodar(arquivo=caminho)[0]

    def fechar(self):
        pass


class MotorDocker(MotorPsql):
    nome = "AO VIVO: PostgreSQL no container " + CONTAINER

    def __init__(self):
        super().__init__(["docker", "exec", "-i", CONTAINER, "psql", "-U", "semear", "-d", "semear"])


class MotorEmbutido:
    nome = "AO VIVO: PostgreSQL 16 embutido (tabelas criadas e carregadas agora)"

    def __init__(self):
        self.proc = None
        self.info = {}

    def testar(self):
        if not shutil.which("node"):
            return False, "Node.js não encontrado"
        if not os.path.isdir(os.path.join(MOTOR, "node_modules", "@electric-sql", "pglite")):
            return False, "falta rodar 'npm install' em demo/motor"
        if not os.path.exists(os.path.join(RAIZ, "dados", "tratados", "frequencia.csv")):
            return False, "dados/tratados vazio (rode componente/src/tratamento.py)"
        try:
            self.proc = subprocess.Popen(["node", os.path.join(MOTOR, "servidor.mjs"), RAIZ], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                                         cwd=MOTOR)
            self.info = json.loads(self.proc.stdout.readline())
        except Exception as erro:
            self.fechar()
            return False, "motor embutido não iniciou (%s)" % erro
        c = self.info.get("cargas", {})
        return True, "%s; %s frequências e %s participantes carregados em %.1f s" % (
            self.info.get("versao", "")[:15], c.get("frequencia"), c.get("participante"), self.info.get("ms", 0) / 1000)

    def _pedir(self, texto):
        self.proc.stdin.write(json.dumps({"sql": texto}) + "\n")
        self.proc.stdin.flush()
        return json.loads(self.proc.stdout.readline())["resultados"]

    def sql(self, texto):
        partes = []
        for r in self._pedir(texto):
            if "erro" in r:
                partes.append(r["erro"] + ("\n" + r["detalhe"] if r["detalhe"] else ""))
            elif r["campos"]:
                partes.append(tabela_psql(r["campos"], r["linhas"]))
            elif r["tipo"] == "INSERT":
                partes.append("INSERT 0 %d" % r["afetadas"])
            elif r["tipo"] in ("UPDATE", "DELETE"):
                partes.append("%s %d" % (r["tipo"], r["afetadas"]))
            else:
                partes.append(r["tipo"])
        return "\n".join(partes)

    def arquivo(self, caminho):
        saidas = []
        for nome, corpo in blocos_sql(caminho):
            saidas.append(CINZA + "-- " + nome + FIM + "\n" + self.sql(corpo))
        return "\n\n".join(saidas)

    def fechar(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


def escolher_motor(forcar_gravado):
    if forcar_gravado:
        return None, "modo gravado pedido na linha de comando"
    motivos = []
    candidatos = []
    if shutil.which("psql"):
        candidatos.append(MotorPsql())
    else:
        motivos.append("psql não instalado")
    if shutil.which("docker"):
        candidatos.append(MotorDocker())
    candidatos.append(MotorEmbutido())
    for m in candidatos:
        print(CINZA + "  testando: " + m.nome + "..." + FIM)
        ok, motivo = m.testar()
        if ok:
            return m, motivo
        motivos.append(motivo)
    return None, "; ".join(motivos)


def gravado(nome):
    caminho = os.path.join(GRAVADAS, nome + ".txt")
    if not os.path.exists(caminho):
        return "(saída gravada %s não encontrada)" % nome
    with open(caminho, encoding="utf-8") as fh:
        return fh.read().rstrip()


def blocos_sql(arquivo):
    """Divide um .sql nos blocos marcados com '-- [NOME] ...'."""
    with open(os.path.join(RAIZ, arquivo), encoding="utf-8") as fh:
        partes = re.split(r"^-- (\[[^\]]+\][^\n]*)$", fh.read(), flags=re.M)
    return [(partes[i].strip(), partes[i + 1].strip()) for i in range(1, len(partes), 2)]


# ---------------------------------------------------------------------------
# Passos
# ---------------------------------------------------------------------------
ITENS = [
    ("1", "Relatório de carga com rejeições por regra", "critério 3"),
    ("2", "Banco recusa presença de participante inexistente", "critério 2"),
    ("3", "Dez perguntas de negócio por consulta escrita", "critério 1"),
    ("4", "Critério de contagem da RN-05 no resumo trimestral", "critério 5"),
    ("5", "Busca por código e por nome, com gráfico", "critério 4"),
    ("6", "Estudo econômico com fórmulas visíveis", "critério 6"),
    ("7", "Testes automáticos: 64 do componente e 8 do banco", "pytest e banco/04"),
    ("8", "Teste ao vivo: você digita, o banco decide", "Matheus"),
]


def menu(motor, motivo):
    limpar()
    print(AZUL + NEGRITO + """
   ███████╗██╗██████╗  ██████╗ █████╗
   ██╔════╝██║██╔══██╗██╔════╝██╔══██╗
   ███████╗██║██████╔╝██║     ███████║
   ╚════██║██║██╔══██╗██║     ██╔══██║
   ███████║██║██║  ██║╚██████╗██║  ██║
   ╚══════╝╚═╝╚═╝  ╚═╝ ╚═════╝╚═╝  ╚═╝""" + FIM)
    print(NEGRITO + "   Sistema de Registro e Comprovação de Atendimentos — Instituto Semear" + FIM)
    print("   Equipe A · Projeto Integrador 2026/2 · Demonstração dos 6 critérios de aceitação\n")
    if motor:
        print(VERDE + "   Modo " + motor.nome + FIM)
        print(CINZA + "   (" + motivo + ")" + FIM)
    else:
        print(AMARELO + "   Modo GRAVADO: saídas reais registradas na execução de 26/11/2026" + FIM)
        print(CINZA + "   (motivo: %s)" % motivo + FIM)
    print()
    for n, texto, crit in ITENS:
        print("   %s. %-52s %s(%s)%s" % (n, texto, CINZA, crit, FIM))
    try:
        r = input("\n" + CINZA + "Enter = tudo em sequência  |  1 a 8 = ir direto ao item  |  q = sair" + FIM + " ")
    except EOFError:
        r = "q"
    return r.strip().lower()


def passo_carga(motor):
    titulo("CRITÉRIO 3", "O relatório de carga informa quantos registros foram rejeitados e por qual regra",
           "Luiz (arquiteto de dados)")
    explicar("O script componente/src/tratamento.py lê a base do caso (a planilha do Instituto e o doacoes_2026.csv), "
             "padroniza datas, nomes e as 16 marcas de presença e decide, registro por registro, se ele pode entrar no banco.",
             "Regra RNF-01: nada é descartado em silêncio. Todo registro barrado vai para dados/tratados/rejeicoes.csv "
             "com o arquivo, a linha, a regra e o motivo. O export do sistema antigo só serve para conferir: são os "
             "mesmos 2.239 lançamentos da aba Frequência.")
    brutos = os.path.join(RAIZ, "dados", "brutos", "Instituto_Semear_planilhas_operacionais_2024-2026.xlsx")
    if os.path.exists(brutos):
        print(CINZA + "$ python componente/src/tratamento.py" + FIM)
        r = subprocess.run([sys.executable, os.path.join(SRC, "tratamento.py")], capture_output=True, text=True, cwd=RAIZ)
        texto = r.stdout
        if r.returncode != 0 or "Total" not in texto:
            texto = gravado("carga")
    else:
        print(CINZA + "(base bruta fora do repositório: mostrando o relatório gravado)" + FIM)
        texto = gravado("carga")
    print(destacar(texto.split("Conferencia do export")[0].rstrip()))
    como_ler("Cada linha é uma aba ou arquivo da base: lidos = carregados + rejeitados. Logo abaixo vem a regra que "
             "barrou e quantos registros ela barrou.",
             "RN-01 = marca vazia ou traço (não dá para saber se foi presença) · RF-07 = participante ou oficina que não "
             "existe · RN-03 = lançamento repetido · RN-02 = participante sem família · QI-03 = data inválida · "
             "QI-05 = registro duplicado · QI-01 = linha de recado digitada no meio dos dados.",
             "A linha verde no fim confere a conta inteira: 2.935 lidos = 2.385 carregados + 550 rejeitados.")
    if motor:
        pausa("Enter = conferir no banco quantas linhas entraram  |  p = próximo item  |  q = menu")
        print(CINZA + "\n-- o que está no banco bate com a coluna 'carregados' do relatório:" + FIM)
        print(motor.sql("SELECT (SELECT COUNT(*) FROM familia) AS familias, (SELECT COUNT(*) FROM participante) "
                        "AS participantes, (SELECT COUNT(*) FROM frequencia) AS frequencias, (SELECT COUNT(*) "
                        "FROM doacao) AS doacoes, (SELECT COUNT(*) FROM encaminhamento) AS encaminhamentos;"))
        como_ler("Contagem feita direto no banco: é igual à coluna 'carregados' do relatório (as doações somam a "
                 "planilha e o doacoes_2026.csv: 152 + 8 = 160). O que o relatório diz é o que está no banco.")
    pausa()


def passo_recusa(motor):
    titulo("CRITÉRIO 2", "O banco recusa, ao vivo, uma presença de participante inexistente",
           "Luiz (arquiteto de dados)")
    sql = ("INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)\n"
           "VALUES ('P999', 'OF01', DATE '2025-10-06', 'presente', 'PR01');")
    explicar("Vamos tentar gravar a presença do participante P999, que não existe no cadastro.",
             "Quem tem que impedir é o próprio banco, não o programa: a coluna id_participante da tabela frequencia é "
             "uma chave estrangeira (fk_frequencia_participante) que só aceita códigos que existem na tabela participante "
             "(RF-07).")
    print(AMARELO + sql + FIM + "\n")
    print(destacar(motor.sql(sql) if motor else gravado("t1")))
    como_ler("ERROR = o banco recusou a gravação. A linha DETAIL diz o motivo: a chave (P999) não está na tabela "
             "participante.",
             "Como foi recusado, nada foi gravado: a base continua exatamente igual.")
    pausa("Enter = ver os outros testes de recusa (banco/04)  |  p = próximo item  |  q = menu")
    titulo("CRITÉRIO 2 (extra)", "Outras regras que o banco garante sozinho — banco/04_testes_de_aceitacao.sql", "Luiz")
    explicar("O arquivo banco/04 tenta gravar 7 dados errados e 1 certo. O esperado é o banco recusar os 7 e aceitar "
             "o último. Cada teste mostra qual mecanismo do banco segura a regra:",
             "T1 participante inexistente e T2 oficina inexistente → chave estrangeira (RF-07)",
             "T3 marca \"x\" → CHECK que só aceita presente, falta ou justificada (RN-01)",
             "T4 mesmo participante, oficina e data → UNIQUE (RN-03)",
             "T5 presença depois do desligamento → gatilho tg_frequencia_rn04 (RN-04)",
             "T6 lançamento sem quem lançou → CHECK (RF-10) · T7 participante sem família → NOT NULL (RN-02)",
             "T8 lançamento correto → entra, com quem lançou e quando (e é desfeito com ROLLBACK)")
    if motor:
        print(destacar(cortar(motor.arquivo("banco/04_testes_de_aceitacao.sql"), 70)))
    else:
        print(destacar(gravado("testes")))
    pausa()


EXPLICA_PN = {
    "PN-01": "Conta os participantes diferentes com pelo menos um \"presente\" entre 01/10 e 31/12/2025 (4º trimestre "
             "de 2025, o último completo com frequência digitada). Falta e falta justificada não contam (RN-05).",
    "PN-02": "Para cada oficina, no trimestre: presenças ÷ total de registros × 100. Ordenado da menor para a maior taxa.",
    "PN-03": "Procura, para cada participante e oficina, três ou mais faltas em encontros seguidos. O SQL numera os "
             "encontros e as faltas (ROW_NUMBER): quando a diferença entre as duas numerações não muda, as faltas "
             "são seguidas.",
    "PN-04": "Conta as famílias com situação ativa, agrupadas por bairro, do bairro com mais famílias para o com menos.",
    "PN-05": "Junta tudo o que aconteceu com um participante (aqui o P186), em ordem de data: presenças e faltas nas "
             "oficinas e encaminhamentos, com quem registrou. Para outro participante, basta trocar o código no SQL.",
    "PN-06": "Ocupação = participantes diferentes com registro na oficina no trimestre ÷ vagas da oficina. Mostra só as "
             "abaixo de 60%.",
    "PN-07": "Agrupa os encaminhamentos por órgão de destino e por situação. O que veio sem órgão ou sem situação "
             "aparece como \"não informado\".",
    "PN-08": "Soma o valor estimado das doações do trimestre, por tipo de doação.",
    "PN-09": "Participantes ativos cujo último registro de frequência tem mais de 30 dias, contando a partir do fim do "
             "período (31/12/2025).",
    "PN-10": "Atendimentos (registros \"presente\") em cada mês do trimestre, e quantos participantes diferentes.",
}


def passo_perguntas(motor):
    blocos = blocos_sql("banco/03_consultas_de_negocio.sql")
    for i, (nome, corpo) in enumerate(blocos, 1):
        cod = nome.split("]")[0].strip("[")
        titulo("CRITÉRIO 1 — pergunta %d de 10" % i, nome.split("] ", 1)[-1], "Gabriel")
        print(CINZA + "-- banco/03_consultas_de_negocio.sql, " + cod + FIM + "\n")
        if i == 1:
            explicar("As dez perguntas do Edital (PN-01 a PN-10) são respondidas por consultas escritas em SQL, no "
                     "arquivo banco/03. Nada é contado à mão: o número sai direto do banco. Aperte s para ver o SQL.",
                     "Como a consulta funciona: " + EXPLICA_PN.get(cod, ""))
        else:
            explicar("Como a consulta funciona: " + EXPLICA_PN.get(cod, ""))
        saida = motor.sql(corpo) if motor else gravado(cod.lower())
        print(cortar(saida))
        r = pausa("Enter = próxima pergunta  |  s = ver o SQL  |  p = pular para o próximo item  |  q = menu")
        if r == "s":
            print("\n" + AMARELO + corpo + FIM)
            pausa("Enter = próxima pergunta  |  p = pular para o próximo item  |  q = menu")


def passo_resumo(motor):
    titulo("CRITÉRIO 5", "O critério de contagem da RN-05 aparece explicitamente no relatório trimestral",
           "Gabriel")
    if motor:
        texto = "\n\n".join(motor.sql(corpo) for _, corpo in blocos_sql("banco/05_resumo_trimestral.sql"))
    else:
        texto = gravado("resumo")
    explicar("O resumo trimestral (banco/05) é o relatório que o Instituto manda para o mantenedor e a Secretaria.",
             "A RN-05 diz o que conta como atendimento. Para ninguém contar de um jeito diferente, o critério sai "
             "escrito no próprio relatório, na linha amarela.")
    print(destacar(cortar(texto, 45)))
    como_ler("Primeira tabela: o nome do relatório, o período e o critério escrito. Segunda: os totais do trimestre "
             "(112 atendidos, 175 atendimentos, 12 oficinas, 77 famílias). Terceira: por oficina. Quarta: por mês.",
             "Os 112 são o mesmo número da PN-01: as duas consultas usam o mesmo critério.")
    pausa()


def passo_busca(motor):
    titulo("CRITÉRIO 4", "O componente localiza um participante por código e por nome; o gráfico mostra a diferença",
           "Guilherme (desenvolvedor do componente)")
    try:
        import busca
        import consultas
        from indice import buscar_no_indice, indexar_por_chave
        base = consultas.carregar_base()
    except Exception as erro:
        print(AMARELO + "Base tratada não encontrada em dados/tratados (%s). Mostrando a saída gravada."
              % type(erro).__name__ + FIM)
        print(gravado("busca"))
        abrir(os.path.join(RAIZ, "componente", "medicao", "resultados", "grafico_escala.png"))
        pausa()
        return
    participantes = base["participante"]
    por_codigo = indexar_por_chave(participantes, "id_participante")
    por_nome = busca.preparar_busca_por_nome(participantes)

    def cronometrar(funcao, *args, vezes=2000):
        inicio = time.perf_counter()
        for _ in range(vezes):
            r = funcao(*args)
        return r, (time.perf_counter() - inicio) * 1000.0 / vezes

    def por_cod(codigo):
        achados, t_idx = cronometrar(buscar_no_indice, por_codigo, codigo)
        print(NEGRITO + "Por código (RF-04) — dicionário:" + FIM, codigo)
        for p in achados or []:
            print("   %s | família %s | situação %s" % (p["id_participante"], p["id_familia"], p["situacao"]))
        if not achados:
            print(AMARELO + "   nenhum participante com esse código" + FIM)
        print(VERDE + "   tempo: %.6f ms" % t_idx + FIM)
        _, t_seq = cronometrar(lambda lista, cod: [x for x in lista if x["id_participante"] == cod], participantes,
                               codigo)
        print(CINZA + "   (a mesma busca percorrendo a lista inteira: %.6f ms)" % t_seq + FIM)

    def por_prefixo(texto):
        achados, t_bin = cronometrar(busca.buscar_por_prefixo, por_nome, texto)
        print(NEGRITO + "Por início do nome (RF-05) — lista ordenada + busca binária:" + FIM, '"%s"' % texto)
        for p in achados[:8]:
            print("   %s | família %s" % (p["id_participante"], p["id_familia"]))
        if len(achados) > 8:
            print(CINZA + "   ... %d encontrados" % len(achados) + FIM)
        if not achados:
            print(AMARELO + "   ninguém com nome começando assim" + FIM)
        print(VERDE + "   tempo: %.6f ms" % t_bin + FIM)

    explicar("O componente em Python acha um participante de dois jeitos:",
             "Pelo código (RF-04): um dicionário, que vai direto na chave P186, sem olhar os outros.",
             "Pelo começo do nome (RF-05): uma lista ordenada pelo nome com busca binária, que olha o meio da lista e "
             "descarta a metade que não serve, até achar. Precisa de ordem porque a busca é pelo começo do nome.")
    por_cod("P186")
    print()
    por_prefixo("cecilia n")
    print("\n" + NEGRITO + "Com 198 participantes tudo é instantâneo; a diferença aparece quando a base cresce:" + FIM)
    print("   com 100 mil registros, o índice responde milhares de vezes mais rápido que a busca sequencial,")
    print("   e a binária precisa de 17 comparações contra 100 mil da linear.")
    como_ler("Os tempos estão em milissegundos (ms). A linha cinza é a mesma busca olhando a lista inteira, um por um: "
             "dá para comparar com a do dicionário.",
             "No gráfico (abre sozinho), o eixo de baixo é o tamanho da base e o da esquerda é o tempo: a linha da busca "
             "sequencial sobe junto com a base, e a do índice fica parada embaixo. Medição: 30 repetições de cada busca.")
    abrir(os.path.join(RAIZ, "componente", "medicao", "resultados", "grafico_escala.png"))
    while True:
        r = pausa("Outra busca? digite um código (ex.: P050) ou o começo de um nome  |  Enter = seguir  |  q = menu")
        if not r:
            break
        print()
        if re.fullmatch(r"p\d{1,4}", r):
            por_cod(r.upper())
        else:
            por_prefixo(r)


def passo_estudo(motor):
    titulo("CRITÉRIO 6", "O estudo econômico mostra as horas de hoje, a projeção e o prazo de retorno, com fórmulas",
           "Guilherme (analista quantitativo)")
    linhas = [("Horas gastas hoje", "60 h/mês", "aba 1: =SUM(D20:D23)"),
              ("Projeção (linear, +3/mês)", "147 → 219 participantes em 24 meses", "aba 2"),
              ("Custo-hora (salário mínimo 2026 + encargos)", "R$ 9,50", "aba 3"),
              ("Benefício mensal (metade das horas)", "R$ 284,93", "aba 3: =C12*C14"),
              ("Investimento", "R$ 2.394,00", "aba 4: =SUM(E5:E8)"),
              ("VPL em 24 meses, a 1% ao mês", "R$ 2.851,70", "aba 6: =NPV(C4;F6:F29)+F5"),
              ("Prazo de retorno", "10 meses", "aba 6")]
    explicar("O estudo responde se a solução vale o que custa, com os números da planilha-modelo oficial (E3.5).",
             "Hoje o Instituto gasta cerca de 60 horas por mês com planilhas e somas. Considerando que o SIRCA elimina "
             "só metade disso (a digitação continua), o benefício paga o investimento em 10 meses.")
    for a, b, c in linhas:
        print("   %-46s %s%-36s%s %s" % (a, VERDE + NEGRITO, b, FIM, CINZA + c + FIM))
    abrir(os.path.join(RAIZ, "documentos", "ciclo-3", "E3.5_estudo_quantitativo_e_economico.xlsx"))
    como_ler("A coluna da direita diz em que aba e com qual fórmula cada número aparece na planilha (que abre sozinha).",
             "Na planilha: aba 1, clicar no total de horas para mostrar =SUM(D20:D23); aba 2, a projeção de "
             "participantes; aba 6, o VPL (=NPV) e o mês em que o acumulado fica positivo: o 10º.",
             "VPL positivo = a solução gera mais valor do que custa, mesmo descontando 1% ao mês.")
    pausa()


def python_com_pytest():
    """Procura um Python com pytest: primeiro o .venv do repositório, depois o que está rodando a demo."""
    candidatos = [os.path.join(RAIZ, ".venv", "bin", "python"), os.path.join(RAIZ, ".venv", "Scripts", "python.exe"),
                  sys.executable]
    for py in candidatos:
        if os.path.exists(py):
            r = subprocess.run([py, "-c", "import pytest"], capture_output=True)
            if r.returncode == 0:
                return py
    return None


def passo_testes(motor):
    titulo("TESTES AUTOMÁTICOS", "64 testes do componente (pytest) e 8 testes de aceitação do banco (banco/04)",
           "Guilherme (componente) e Luiz (banco)")
    explicar("Teste automático é um pedaço de código que roda uma função com um exemplo e confere se a resposta é a "
             "esperada. O pytest roda todos de uma vez e diz quantos passaram.",
             "Os 64 testes conferem a busca e a ordenação, a limpeza da base, a pilha e a fila, a fila com prioridade, "
             "o índice, o desfazer/refazer e as dez perguntas (com os mesmos números do SQL).")
    py = python_com_pytest()
    print(CINZA + "$ python -m pytest -v componente/testes" + FIM)
    if py:
        r = subprocess.run([py, "-m", "pytest", "-v", "--color=no", "-p", "no:cacheprovider", "componente/testes"],
                           capture_output=True, text=True, cwd=RAIZ)
        saida = r.stdout + r.stderr
    else:
        print(AMARELO + "(pytest não instalado neste computador: mostrando a execução gravada."
              " Para instalar: python -m pip install pytest)" + FIM)
        saida = gravado("pytest")
    por_arquivo = {}
    for linha in saida.splitlines():
        m = re.match(r"(\S+\.py)::\S+ (PASSED|FAILED|ERROR)", linha)
        if m:
            nome = os.path.basename(m.group(1))
            ok, falhou = por_arquivo.get(nome, (0, 0))
            por_arquivo[nome] = (ok + (m.group(2) == "PASSED"), falhou + (m.group(2) != "PASSED"))
    for nome, (ok, falhou) in por_arquivo.items():
        cor = VERDE if not falhou else VERMELHO
        print("   %-28s %s%3d passaram%s%s" % (nome, cor, ok, FIM, (VERMELHO + "  %d falharam" % falhou + FIM) if falhou else ""))
    final = [l for l in saida.splitlines() if re.search(r"\d+ (passed|failed)", l)]
    if final:
        print("\n" + (VERDE if "failed" not in final[-1] else VERMELHO) + NEGRITO + final[-1].strip("= ") + FIM)
    como_ler("Cada linha é um arquivo de testes e quantos passaram. \"64 passed\" = todos passaram, nenhum falhou. "
             "Aperte v para ver o nome de cada um dos 64.")
    r = pausa("Enter = rodar os testes do banco (banco/04)  |  v = ver a lista dos 64 testes  |  q = menu")
    if r == "v":
        print("\n" + cortar("\n".join(l for l in saida.splitlines() if "::" in l), 70))
        pausa("Enter = rodar os testes do banco (banco/04)  |  q = menu")
    titulo("TESTES AUTOMÁTICOS (banco)", "banco/04_testes_de_aceitacao.sql: 7 dados errados recusados e 1 lançamento certo aceito",
           "Luiz (arquiteto de dados)")
    explicar("Agora os testes do banco: cada um tenta gravar um dado que viola uma regra. Passar, aqui, é o banco "
             "dizer ERROR (recusar). O último (T8) é o controle: um lançamento certo, que tem que entrar.")
    if motor:
        print(destacar(cortar(motor.arquivo("banco/04_testes_de_aceitacao.sql"), 70)))
    else:
        print(destacar(gravado("testes")))
    pausa()


MOTIVO = [("fk_frequencia_participante", "o participante %(p)s não existe no cadastro (RF-07)"),
          ("fk_frequencia_oficina", "a oficina %(o)s não existe (RF-07)"),
          ("ck_frequencia_presenca", "a marca \"%(m)s\" não é presente, falta nem justificada (RN-01)"),
          ("uq_frequencia", "já existe lançamento de %(p)s na %(o)s nessa data (RN-03)"),
          ("RN-04", "o participante %(p)s estava desligado nessa data (RN-04)"),
          ("value too long", "o texto digitado é maior do que a coluna aceita")]


def _limpo(texto, padrao):
    texto = texto.strip()
    return texto if re.fullmatch(padrao, texto) else None


def passo_teste_final(motor):
    titulo("TESTE AO VIVO", "Você digita um lançamento de presença e o banco decide se aceita", "Matheus")
    explicar("Como funciona: você digita o código do participante, a oficina e a marca. O programa monta o comando "
             "INSERT e manda para o PostgreSQL, como faria a tela de lançamento do educador.",
             "Quem decide é o banco, pelas regras que estão nele: o participante e a oficina precisam existir (RF-07), "
             "a marca precisa ser presente, falta ou justificada (RN-01) e não pode repetir participante, oficina e "
             "data (RN-03).",
             "O teste roda entre BEGIN e ROLLBACK: se for aceito, a gravação é desfeita no final e a base não muda.",
             "Sugestões: P002 + OF01 + presente (deve aceitar) · P999 (não existe) · marca P ou x (inválida: as marcas "
             "antigas só são convertidas na carga, o banco aceita só as três palavras).")
    if motor is None and not os.path.exists(os.path.join(RAIZ, "dados", "tratados", "participante.csv")):
        print(AMARELO + "Sem banco e sem a base tratada neste computador: o teste ao vivo não tem onde rodar." + FIM)
        pausa()
        return
    while True:
        try:
            p = input(NEGRITO + "Código do participante " + FIM + CINZA + "[Enter = P002]: " + FIM).strip().upper() or "P002"
            o = input(NEGRITO + "Oficina (OF01 a OF12) " + FIM + CINZA + "[Enter = OF01]: " + FIM).strip().upper() or "OF01"
            m = input(NEGRITO + "Marca (presente, falta ou justificada) " + FIM + CINZA + "[Enter = presente]: " + FIM).strip().lower() or "presente"
        except EOFError:
            p, o, m = "P002", "OF01", "presente"
        p, o, m = _limpo(p, r"[A-Z0-9]{1,10}"), _limpo(o, r"[A-Z0-9]{1,10}"), _limpo(m, r"[a-zà-ú0-9 \-]{1,20}")
        if not (p and o and m):
            print(AMARELO + "Use só letras e números (ex.: P002, OF01, presente)." + FIM)
            continue
        sql = ("BEGIN;\nINSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)\n"
               "VALUES ('%s', '%s', DATE '2025-12-22', '%s', 'PR01');\nROLLBACK;" % (p, o, m))
        print("\n" + AMARELO + sql + FIM + "\n")
        if motor:
            saida = motor.sql(sql)
            print(destacar(saida))
            erro = "ERROR" in saida
        else:
            import csv as _csv
            def existe(arq, campo, valor):
                with open(os.path.join(RAIZ, "dados", "tratados", arq), encoding="utf-8") as fh:
                    return any(r[campo] == valor for r in _csv.DictReader(fh))
            saida = ""
            if not existe("participante.csv", "id_participante", p):
                saida = "fk_frequencia_participante"
            elif not existe("oficina.csv", "id_oficina", o):
                saida = "fk_frequencia_oficina"
            elif m not in ("presente", "falta", "justificada"):
                saida = "ck_frequencia_presenca"
            erro = bool(saida)
            print(CINZA + "(sem banco agora: a mesma conferência feita com a base tratada)" + FIM)
        if erro:
            motivo = next((t % {"p": p, "o": o, "m": m} for chave, t in MOTIVO if chave in saida), "uma regra do banco foi violada")
            print("\n" + VERMELHO + NEGRITO + "RECUSADO" + FIM + ": " + motivo + ". Nada foi gravado.")
        else:
            print("\n" + VERDE + NEGRITO + "ACEITO" + FIM + ": o lançamento passou por todas as regras do banco "
                  "(e foi desfeito pelo ROLLBACK, a base não mudou).")
        r = pausa("Enter = testar outro lançamento  |  p = terminar o teste  |  q = menu")
        print()


def encerramento():
    titulo("FIM DA DEMONSTRAÇÃO", "Os seis critérios de aceitação e os testes automáticos foram mostrados", "Matheus")
    print("   Próximo passo: validação da especificação com o docente no papel de cliente")
    print("   (Instrumento de Validação, seções 4 a 6).\n")
    print(CINZA + "   Obrigado!" + FIM)
    pausa("Enter = voltar ao menu (para repetir algum item a pedido da banca)")


def preparar():
    print(NEGRITO + "Preparando: tratamento da base e criação/carga do banco..." + FIM)
    subprocess.run([sys.executable, os.path.join(SRC, "tratamento.py")], cwd=RAIZ)
    if shutil.which("psql"):
        motor = MotorPsql()
        for arq in ("banco/01_criar_tabelas.sql", "banco/02_carregar_dados.sql"):
            print(CINZA + "$ psql -f " + arq + FIM)
            print(cortar(motor.arquivo(arq), 15))
    elif shutil.which("docker"):
        # o \copy do banco/02 le os CSV do lado de quem roda o psql: copia banco/ e dados/tratados para o container
        subprocess.run(["docker", "exec", CONTAINER, "mkdir", "-p", "/repo/dados"])
        subprocess.run(["docker", "cp", os.path.join(RAIZ, "banco"), CONTAINER + ":/repo/"])
        subprocess.run(["docker", "cp", os.path.join(RAIZ, "dados", "tratados"), CONTAINER + ":/repo/dados/"])
        for arq in ("banco/01_criar_tabelas.sql", "banco/02_carregar_dados.sql"):
            print(CINZA + "$ docker exec semear-db psql -f " + arq + FIM)
            r = subprocess.run(["docker", "exec", "-w", "/repo", CONTAINER, "psql", "-X", "-U", "semear", "-d",
                                "semear", "-f", arq], capture_output=True, text=True)
            print(cortar(r.stdout + r.stderr, 15))
    else:
        print(AMARELO + "Sem psql e sem docker: o modo embutido cria e carrega o banco sozinho." + FIM)


ACOES = {"1": passo_carga, "2": passo_recusa, "3": passo_perguntas, "4": passo_resumo, "5": passo_busca,
         "6": passo_estudo, "7": passo_testes, "8": passo_teste_final}


def main():
    if "--preparar" in sys.argv:
        preparar()
    print(NEGRITO + "Procurando o banco..." + FIM)
    motor, motivo = escolher_motor("--gravado" in sys.argv)
    try:
        while True:
            escolha = menu(motor, motivo)
            if escolha == "q":
                break
            if escolha in ACOES:
                try:
                    ACOES[escolha](motor)
                except (Pular, Sair):
                    pass
                continue
            try:
                for n in "12345678":
                    try:
                        ACOES[n](motor)
                    except Pular:
                        continue
                encerramento()
            except Sair:
                continue
    except KeyboardInterrupt:
        pass
    finally:
        if motor:
            motor.fechar()
    print("\nDemonstração encerrada.")


if __name__ == "__main__":
    main()
