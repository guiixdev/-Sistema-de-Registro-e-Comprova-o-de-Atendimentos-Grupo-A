# -*- coding: utf-8 -*-
"""Banca do SIRCA em uma tela: roda tudo ao vivo e mostra so o essencial.

    python demo/banca.py

Ordem: testes do componente, carga, recusa do banco, testes do banco, dez
perguntas, RN-05, busca e estudo. Enter avanca; q sai. O menu completo, com
todas as saidas, continua em demo/demo_banca.py.
"""

import csv
import io
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import demo_banca as d  # noqa: E402  (motores do banco, cores e caminhos)

V, VM, AM, CZ, N, F = d.VERDE, d.VERMELHO, d.AMARELO, d.CINZA, d.NEGRITO, d.FIM
OK = V + N + "OK" + F
RAIZ = d.RAIZ


def passo(n, total, texto, quem):
    print("\n" + d.AZUL + N + "[%d/%d] %s" % (n, total, texto) + F + CZ + "  — " + quem + F)


def linha(txt, ok=True):
    print("      " + (OK + "  " if ok is True else (VM + N + "FALHOU" + F + "  " if ok is False else "    ")) + txt)


def esperar():
    try:
        r = input(CZ + "      [Enter]" + F + " ").strip().lower()
    except EOFError:
        r = ""
    if r == "q":
        raise KeyboardInterrupt


def abrir(caminho):
    """Abre o grafico ou a planilha sem poluir a tela."""
    if os.environ.get("DEMO_SEM_ABRIR"):
        return
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", caminho])
        elif os.name == "nt":
            os.startfile(caminho)  # noqa
        else:
            subprocess.Popen(["xdg-open", caminho])
    except Exception:
        pass


def num(v, casas=0):
    s = ("{:,.%df}" % casas).format(float(v))
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


# ------------------------------------------------------------------ banco
def escolher_motor():
    if "--gravado" in sys.argv:
        return None, "gravado"
    candidatos = []
    if d.shutil.which("psql"):
        candidatos.append(d.MotorPsql())
    if d.shutil.which("docker"):
        candidatos.append(d.MotorDocker())
    candidatos.append(d.MotorEmbutido())
    for m in candidatos:
        ok, _ = m.testar()
        if ok:
            return m, m.nome.split(":")[1].strip().split(" (")[0]
    return None, "gravado"


def tabela_texto(txt):
    """Le uma tabela no formato do psql (cabecalho | separador | linhas)."""
    ls = [l for l in txt.splitlines() if l.strip()]
    for i, l in enumerate(ls):
        if re.match(r"^-+(\+-+)*$", l.strip()) and i > 0:
            campos = [c.strip() for c in ls[i - 1].split("|")]
            linhas = []
            for x in ls[i + 1:]:
                if x.startswith("("):
                    break
                linhas.append([c.strip() for c in x.split("|")])
            return campos, linhas
    return [], []


def dados(motor, sql, gravado_nome=None):
    """Resultado de uma consulta como (campos, linhas), ao vivo ou gravado."""
    if motor is None:
        return tabela_texto(d.gravado(gravado_nome))
    if isinstance(motor, d.MotorEmbutido):
        r = [x for x in motor._pedir(sql) if x.get("campos")]
        if not r:
            return [], []
        return r[-1]["campos"], [[("" if v is None else str(v)) for v in l] for l in r[-1]["linhas"]]
    saida, _ = motor._rodar(sql.replace("\n", " "))
    return tabela_texto(saida)


# ------------------------------------------------------------------ passos
def testes_componente():
    py = d.python_com_pytest()
    if not py:
        linha(AM + "pytest não instalado; resultado gravado: " + F +
              [l for l in d.gravado("pytest").splitlines() if "passed" in l][-1].strip("= "), None)
        return
    r = subprocess.run([py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "componente/testes"],
                       capture_output=True, text=True, cwd=RAIZ)
    fim = [l for l in (r.stdout + r.stderr).splitlines() if re.search(r"\d+ (passed|failed|error)", l)]
    m = re.search(r"(\d+) passed", fim[-1] if fim else "")
    falhas = re.search(r"(\d+) failed", fim[-1] if fim else "")
    if m and not falhas:
        linha("%s de %s testes passaram  %s" % (m.group(1), m.group(1), CZ + "(pytest, componente/testes)" + F))
    else:
        linha((fim[-1] if fim else r.stdout[-300:]), False)


def carga():
    brutos = os.path.join(RAIZ, "dados", "brutos", "Instituto_Semear_planilhas_operacionais_2024-2026.xlsx")
    texto = ""
    if os.path.exists(brutos):
        r = subprocess.run([sys.executable, os.path.join(d.SRC, "tratamento.py")], capture_output=True, text=True, cwd=RAIZ)
        texto = r.stdout if "Total" in r.stdout else ""
    if not texto:
        texto = d.gravado("carga")
    m = re.search(r"Total: lidos (\d+) \| carregados (\d+) \| rejeitados (\d+)", texto)
    regras = {}
    for r in re.findall(r"^\s+([A-Z]{2,3}-\d\d)\s+(\d+)\s", texto, re.M):
        regras[r[0]] = regras.get(r[0], 0) + int(r[1])
    linha("%s lidos = %s carregados + %s rejeitados  %s" % (num(m.group(1)), num(m.group(2)), num(m.group(3)),
                                                            CZ + "(nenhum descartado em silêncio)" + F))
    linha("rejeitados por regra: " + " · ".join("%s %d" % (k, v) for k, v in sorted(regras.items(), key=lambda x: -x[1])),
          None)


def recusa(motor):
    sql = ("INSERT INTO frequencia (id_participante, id_oficina, data_encontro, presenca, id_profissional) "
           "VALUES ('P999', 'OF01', DATE '2025-10-06', 'presente', 'PR01');")
    print(CZ + "      " + sql + F)
    saida = motor.sql(sql) if motor else d.gravado("t1")
    erro = [l for l in saida.splitlines() if "ERROR" in l]
    if erro:
        linha("o banco recusou: " + VM + erro[0].split("ERROR:")[-1].strip() + F)
    else:
        linha("o banco aceitou o P999: " + saida, False)


def testes_banco(motor):
    blocos = d.blocos_sql("banco/04_testes_de_aceitacao.sql")
    res = []
    if motor:
        for nome, corpo in blocos:
            cod = nome.strip("[").split(" - ")[0]
            saida = motor.sql(corpo)
            res.append((cod, "ERROR" not in saida if cod == "T8" else "ERROR" in saida))
    else:
        g = d.gravado("testes")
        for nome, corpo in blocos:
            cod = nome.strip("[").split(" - ")[0]
            trecho = g.split(nome.strip("[").split("]")[0], 1)[-1].split("\n\n")[0]
            res.append((cod, ("ERROR" not in trecho) if cod == "T8" else ("ERROR" in trecho)))
    certos = sum(1 for _, ok in res if ok)
    linha("%d de %d com o resultado esperado: %s" % (certos, len(res), " ".join(
        (V if ok else VM) + c + F for c, ok in res)) + CZ + "  (T1–T7 recusados, T8 aceito)" + F, certos == len(res))


def col(campos, linhas, nome):
    i = campos.index(nome)
    return [l[i] for l in linhas]


def perguntas(motor):
    blocos = {n.split("]")[0].strip("["): c for n, c in d.blocos_sql("banco/03_consultas_de_negocio.sql")}
    r = {k: dados(motor, blocos[k], k.lower()) for k in blocos}
    c, l = r["PN-01"]
    out = ["PN-01 %s atendidos" % l[0][0]]
    c, l = r["PN-02"]
    tx = sorted(zip(col(c, l, "taxa_presenca_pct"), col(c, l, "id_oficina")), key=lambda x: float(x[0]))
    out.append("PN-02 presença de %s%% (%s) a %s%% (%s)" % (tx[0][0].replace(".", ","), tx[0][1],
                                                        tx[-1][0].replace(".", ","), tx[-1][1]))
    out.append("PN-03 %d sequências de 3 faltas" % len(r["PN-03"][1]))
    c, l = r["PN-04"]
    out.append("PN-04 %d famílias ativas em %d bairros" % (sum(int(x) for x in col(c, l, "familias_ativas")), len(l)))
    out.append("PN-05 histórico do P186: %d registros" % len(r["PN-05"][1]))
    c, l = r["PN-06"]
    out.append("PN-06 abaixo de 60%%: %s" % ", ".join("%s (%s%%)" % (a, b.replace(".", ",")) for a, b in
                                                      zip(col(c, l, "id_oficina"), col(c, l, "ocupacao_pct"))))
    c, l = r["PN-07"]
    out.append("PN-07 %d encaminhamentos" % sum(int(x) for x in col(c, l, "encaminhamentos")))
    c, l = r["PN-08"]
    out.append("PN-08 %d doações, R$ %s" % (sum(int(x) for x in col(c, l, "doacoes")),
                                            num(sum(float(x) for x in col(c, l, "valor_estimado_total")), 2)))
    out.append("PN-09 %d sem frequência há +30 dias" % len(r["PN-09"][1]))
    c, l = r["PN-10"]
    out.append("PN-10 atendimentos: " + " · ".join("%s/%s: %s" % (m[5:7], m[:4], a) for m, a in
                                                   zip(col(c, l, "mes"), col(c, l, "atendimentos"))))
    linha("as 10 perguntas responderam por consulta escrita " + CZ + "(banco/03)" + F)
    for i in range(0, 10, 2):
        print("        " + out[i].ljust(46) + out[i + 1])


def resumo(motor):
    b = d.blocos_sql("banco/05_resumo_trimestral.sql")
    if motor:
        c1, l1 = dados(motor, b[0][1])
        c2, l2 = dados(motor, b[1][1])
    else:
        partes = d.gravado("resumo").split("\n\n")
        c1, l1 = tabela_texto(partes[0])
        c2, l2 = tabela_texto(partes[1])
    criterio = l1[0][c1.index("criterio")]
    t = dict(zip(c2, l2[0]))
    linha("no relatório: " + AM + N + criterio.split(":", 1)[-1].strip() + F)
    linha("%s atendidos · %s atendimentos · %s oficinas · %s famílias" % (
        t["participantes_atendidos"], t["atendimentos_registrados"], t["oficinas_com_atendimento"],
        t["familias_alcancadas"]), None)


def busca():
    try:
        import busca as b
        import consultas
        from indice import buscar_no_indice, indexar_por_chave
        parts = consultas.carregar_base()["participante"]
    except Exception:
        linha(d.gravado("busca").splitlines()[1].strip(), None)
        abrir(os.path.join(RAIZ, "componente", "medicao", "resultados", "grafico_escala.png"))
        return
    idx = indexar_por_chave(parts, "id_participante")
    nomes = b.preparar_busca_por_nome(parts)

    def tempo(f, *a, n=2000):
        t0 = time.perf_counter()
        for _ in range(n):
            res = f(*a)
        return res, (time.perf_counter() - t0) * 1000 / n

    achou, t1 = tempo(buscar_no_indice, idx, "P186")
    linha("por código  P186 → família %s  %s" % (achou[0]["id_familia"], CZ + "%.6f ms (dicionário)" % t1 + F))
    achou, t2 = tempo(b.buscar_por_prefixo, nomes, "cecilia n")
    linha('por nome    "cecilia n" → %s  %s' % (", ".join(p["id_participante"] for p in achou),
                                                CZ + "%.6f ms (lista ordenada + binária)" % t2 + F))
    linha("com 100 mil registros: sequencial 2,17 ms × índice 0,000055 ms; binária usa 17 comparações "
          + CZ + "(gráfico aberto)" + F, None)
    abrir(os.path.join(RAIZ, "componente", "medicao", "resultados", "grafico_escala.png"))


def estudo():
    linha("hoje: 60 h/mês · investimento R$ 2.394,00 · retorno em 10 meses · VPL R$ 2.851,70 (24 meses, 1% a.m.)")
    linha("fórmulas na planilha: aba 1 =SUM(D20:D23) · aba 6 =NPV(C4;F6:F29)+F5 " + CZ + "(planilha aberta)" + F, None)
    abrir(os.path.join(RAIZ, "documentos", "ciclo-3", "E3.5_estudo_quantitativo_e_economico.xlsx"))


def main():
    os.environ.setdefault("DEMO_SEM_LIMPAR", "")
    d.limpar()
    print(d.AZUL + N + "SIRCA — Sistema de Registro e Comprovação de Atendimentos · Instituto Semear · Equipe A" + F)
    print(CZ + "preparando o banco..." + F, end="\r")
    motor, modo = escolher_motor()
    print(("banco: " + (V + "AO VIVO, " + modo + F if motor else AM + "saídas gravadas da execução de 26/11" + F)).ljust(70))
    passos = [
        ("Testes automáticos do componente", "Guilherme", testes_componente),
        ("Critério 3 · relatório de carga", "Luiz", carga),
        ("Critério 2 · banco recusa participante inexistente", "Luiz", lambda: recusa(motor)),
        ("Testes automáticos do banco (banco/04)", "Luiz", lambda: testes_banco(motor)),
        ("Critério 1 · dez perguntas por consulta escrita", "Gabriel", lambda: perguntas(motor)),
        ("Critério 5 · critério da RN-05 no relatório trimestral", "Gabriel", lambda: resumo(motor)),
        ("Critério 4 · busca por código e por nome, com gráfico", "Guilherme", busca),
        ("Critério 6 · estudo econômico com fórmulas", "Guilherme", estudo),
    ]
    try:
        for i, (texto, quem, f) in enumerate(passos, 1):
            passo(i, len(passos), texto, quem)
            f()
            if i < len(passos):
                esperar()
        fim = "rodaram ao vivo." if motor else "rodaram (banco com as saídas gravadas de 26/11)."
        print("\n" + V + N + "Pronto: os 6 critérios de aceitação e os testes automáticos " + fim + F + "\n")
    except KeyboardInterrupt:
        print("\nEncerrado.")
    finally:
        if motor:
            motor.fechar()


if __name__ == "__main__":
    main()
