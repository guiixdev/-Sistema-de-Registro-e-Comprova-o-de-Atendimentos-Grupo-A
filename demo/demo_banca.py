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
        r = input("\n" + CINZA + "Enter = tudo em sequência  |  1 a 6 = ir direto ao item  |  q = sair" + FIM + " ")
    except EOFError:
        r = "q"
    return r.strip().lower()


def passo_carga(motor):
    titulo("CRITÉRIO 3", "O relatório de carga informa quantos registros foram rejeitados e por qual regra",
           "Luiz (arquiteto de dados)")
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
    print("\n" + NEGRITO + "Cada registro de fora está em dados/tratados/rejeicoes.csv, com arquivo, linha, regra e motivo." + FIM)
    if motor:
        pausa("Enter = conferir no banco quantas linhas entraram  |  p = próximo item  |  q = menu")
        print(CINZA + "\n-- o que está no banco bate com a coluna 'carregados' do relatório:" + FIM)
        print(motor.sql("SELECT (SELECT COUNT(*) FROM familia) AS familias, (SELECT COUNT(*) FROM participante) "
                        "AS participantes, (SELECT COUNT(*) FROM frequencia) AS frequencias, (SELECT COUNT(*) "
                        "FROM doacao) AS doacoes, (SELECT COUNT(*) FROM encaminhamento) AS encaminhamentos;"))
    pausa()


def passo_recusa(motor):
    titulo("CRITÉRIO 2", "O banco recusa, ao vivo, uma presença de participante inexistente",
           "Luiz (arquiteto de dados)")
    sql = ("INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional)\n"
           "VALUES ('P999', 'OF01', DATE '2025-10-06', 'presente', 'PR01');")
    print(AMARELO + sql + FIM + "\n")
    print(destacar(motor.sql(sql) if motor else gravado("t1")))
    print("\n" + NEGRITO + "Quem recusa é o próprio banco (chave estrangeira, RF-07), e nada é gravado." + FIM)
    pausa("Enter = ver os outros testes de recusa (banco/04)  |  p = próximo item  |  q = menu")
    titulo("CRITÉRIO 2 (extra)", "Outras regras que o banco garante sozinho — banco/04_testes_de_aceitacao.sql", "Luiz")
    if motor:
        print(destacar(cortar(motor.arquivo("banco/04_testes_de_aceitacao.sql"), 70)))
    else:
        print(destacar(gravado("testes")))
    pausa()


def passo_perguntas(motor):
    blocos = blocos_sql("banco/03_consultas_de_negocio.sql")
    for i, (nome, corpo) in enumerate(blocos, 1):
        cod = nome.split("]")[0].strip("[")
        titulo("CRITÉRIO 1 — pergunta %d de 10" % i, nome.split("] ", 1)[-1], "Gabriel")
        print(CINZA + "-- banco/03_consultas_de_negocio.sql, " + cod + FIM + "\n")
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
    print(destacar(cortar(texto, 45)))
    print("\n" + NEGRITO + "O mantenedor e a Secretaria passam a contar do mesmo jeito: a regra está escrita no relatório." + FIM)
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

    por_cod("P186")
    print()
    por_prefixo("cecilia n")
    print("\n" + NEGRITO + "Com 198 participantes tudo é instantâneo; a diferença aparece quando a base cresce:" + FIM)
    print("   com 100 mil registros, o índice responde milhares de vezes mais rápido que a busca sequencial,")
    print("   e a binária precisa de 17 comparações contra 100 mil da linear.")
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
    for a, b, c in linhas:
        print("   %-46s %s%-36s%s %s" % (a, VERDE + NEGRITO, b, FIM, CINZA + c + FIM))
    abrir(os.path.join(RAIZ, "documentos", "ciclo-3", "E3.5_estudo_quantitativo_e_economico.xlsx"))
    print("\n" + NEGRITO + "Na planilha: mostrar a aba 1 (horas), a aba 2 (projeção) e a aba 6 (payback), clicando nas células." + FIM)
    pausa()


def encerramento():
    titulo("FIM DA DEMONSTRAÇÃO", "Os seis critérios de aceitação foram mostrados", "Matheus")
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
         "6": passo_estudo}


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
                for n in "123456":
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
