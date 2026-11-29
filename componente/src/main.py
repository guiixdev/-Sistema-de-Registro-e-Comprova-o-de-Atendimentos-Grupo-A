# -*- coding: utf-8 -*-
"""Ponto de entrada do componente de organizacao e recuperacao.

Execute a partir da raiz do repositorio:
    python componente/src/main.py

O componente le os CSV de dados/tratados/ (nao acessa o banco). A opcao 1
gera esses arquivos a partir de dados/brutos/.
"""

import os
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "medicao"))

import busca  # noqa: E402
import consultas  # noqa: E402
import fila_atendimento as fa  # noqa: E402
import sessao as ss  # noqa: E402
from carregador import TRATADOS, normalizar_codigo, normalizar_data  # noqa: E402
from indice import buscar_no_indice, indexar_por_chave  # noqa: E402

PRESENCA_CURTA = {"p": "presente", "f": "falta", "j": "justificada"}


def perguntar(texto):
    """input() que trata o fim da entrada (Ctrl+D ou arquivo redirecionado)."""
    try:
        return input(texto).strip()
    except EOFError:
        print()
        return "0"


# ---------------------------------------------------------------------------
# Estado do programa (dicionario, montado uma vez a cada carga)
# ---------------------------------------------------------------------------
def montar_estado(estado):
    """Le os CSV tratados e monta indice por codigo e lista ordenada por nome."""
    try:
        base = consultas.carregar_base()
    except FileNotFoundError:
        estado["base"] = None
        return False
    estado["base"] = base
    estado["por_codigo"] = indexar_por_chave(base["participante"], "id_participante")
    estado["por_nome"] = busca.preparar_busca_por_nome(base["participante"])
    estado["oficinas"] = indexar_por_chave(base["oficina"], "id_oficina")
    estado["familias"] = indexar_por_chave(base["familia"], "id_familia")
    # RN-03: participante + oficina + data que ja existem na base
    estado["ja_lancados"] = {(f["id_participante"], f["id_oficina"], f["data_encontro"])
                             for f in base["frequencia"]}
    return True


def exige_base(estado):
    if estado.get("base") is None:
        print("Base tratada nao encontrada em %s. Rode a opcao 1 primeiro." % TRATADOS)
        return False
    return True


def mostrar_participante(p):
    print("  %s | %s | familia %s | nascimento %s | situacao %s"
          % (p["id_participante"], p["nome"], p["id_familia"], p["nascimento"] or "-", p["situacao"]))


def localizar(estado, texto):
    """Codigo (P022) vai ao indice; o resto e tratado como nome ou prefixo.

    Devolve (lista de participantes, como buscou, tempo em ms).
    """
    codigo = normalizar_codigo(texto, "P")
    inicio = time.perf_counter()
    if codigo:
        achados = buscar_no_indice(estado["por_codigo"], codigo)
        como = "codigo, indice hash"
    else:
        achados = busca.buscar_por_nome(estado["por_nome"], texto)
        como = "nome exato, busca binaria"
        if not achados:
            achados = busca.buscar_por_prefixo(estado["por_nome"], texto)
            como = "prefixo do nome, busca binaria"
    return achados, como, (time.perf_counter() - inicio) * 1000.0


# ---------------------------------------------------------------------------
# Opcoes do menu
# ---------------------------------------------------------------------------
def opcao_carregar(estado):
    try:
        import tratamento
    except SystemExit as erro:     # tratamento.py encerra se faltar openpyxl
        print(erro)
        return
    situacao = tratamento.main()
    if situacao != 0:
        print("ATENCAO: o fechamento lidos = carregados + rejeitados falhou.")
    if montar_estado(estado):
        print("Base recarregada: %d participantes, %d registros de frequencia."
              % (len(estado["base"]["participante"]), len(estado["base"]["frequencia"])))


def opcao_qualidade(estado):
    caminho = os.path.join(TRATADOS, "relatorio_carga.txt")
    if not os.path.exists(caminho):
        print("Relatorio de carga nao encontrado. Rode a opcao 1 primeiro.")
        return
    with open(caminho, encoding="utf-8") as fh:
        print(fh.read())
    print("Detalhe de cada registro rejeitado: dados/tratados/rejeicoes.csv")
    print("Detalhe de cada valor corrigido:    dados/tratados/correcoes.csv")


def opcao_buscar(estado):
    if not exige_base(estado):
        return
    texto = perguntar("Codigo (ex.: P022) ou nome / inicio do nome (ex.: cecilia n): ")
    if not texto:
        return
    achados, como, ms = localizar(estado, texto)
    if not achados:
        print("Nenhum participante encontrado (%s). Tempo: %.4f ms" % (como, ms))
        return
    for p in achados:
        mostrar_participante(p)
    print("%d encontrado(s) | busca por %s | tempo: %.4f ms | base: %d participantes"
          % (len(achados), como, ms, len(estado["base"]["participante"])))


def opcao_historico(estado):
    if not exige_base(estado):
        return
    texto = perguntar("Codigo ou nome do participante (Enter = %s): " % consultas.PARTICIPANTE_EXEMPLO)
    achados, _, _ = localizar(estado, texto or consultas.PARTICIPANTE_EXEMPLO)
    if len(achados) != 1:
        if achados:
            print("Mais de um participante com esse nome; use o codigo:")
            for p in achados:
                mostrar_participante(p)
        else:
            print("Participante nao encontrado.")
        return
    p = achados[0]
    mostrar_participante(p)
    print(consultas.formatar_tabela(consultas.pn05(estado["base"], p["id_participante"])))


def opcao_medir(estado):
    if not exige_base(estado):
        return
    import executar_medicao as em
    print("Medindo as quatro buscas na base real (%d repeticoes, %d de aquecimento descartadas)..."
          % (em.REPETICOES, em.AQUECIMENTO))
    linhas = em.medir_base_real()
    print("%-30s | %-6s | %12s | %12s | %12s | %s"
          % ("busca", "caso", "mediana (ms)", "minimo (ms)", "maximo (ms)", "comparacoes"))
    for l in linhas:
        print("%-30s | %-6s | %12.6f | %12.6f | %12.6f | %s"
              % (em.ROTULO[l["algoritmo"]], l["caso"], l["mediana_ms"], l["minimo_ms"], l["maximo_ms"],
                 "1 acesso" if l["algoritmo"] == "codigo_indice" else em.comp(l["comparacoes_mediana"])))
    print("Caso medio: alvos sorteados com random.Random(%d)." % em.SEMENTE)
    print("Para as bases ampliadas (ate 100.000) e os graficos:")
    print("    python componente/medicao/executar_medicao.py")


def opcao_fila(estado):
    fila = estado["fila"]
    while True:
        print()
        print("FILA DA ASSISTENTE SOCIAL - %d aguardando" % fa.tamanho(fila))
        print("1 - Registrar chegada")
        print("2 - Chamar o proximo")
        print("3 - Ver a fila")
        print("0 - Voltar")
        op = perguntar("Opcao: ")
        if op == "0":
            return
        if op == "1":
            registrar_chegada(estado)
        elif op == "2":
            ficha = fa.chamar_proximo(fila)
            if ficha is None:
                print("Fila vazia.")
            else:
                print("Chamando: %s (chegada %d as %s%s)"
                      % (ficha["pessoa"], ficha["ordem"], ficha["hora_chegada"],
                         ", prioridade: " + fa.PRIORIDADES[ficha["prioridade"]] if ficha["prioridade"] else ""))
        elif op == "3":
            mostrar_fila(fila)
        else:
            print("Opcao invalida.")


def registrar_chegada(estado):
    texto = perguntar("Codigo da familia (ex.: F002) ou nome da pessoa: ")
    if not texto:
        return
    pessoa, sugestao = texto, ""
    codigo = normalizar_codigo(texto, "F")
    if codigo and estado.get("base") is not None:
        familia = buscar_no_indice(estado["familias"], codigo)
        if familia:
            f = familia[0]
            pessoa = "%s - %s (responsavel)" % (codigo, f["responsavel"])
            if fa.eh_idoso(normalizar_data(f["nascimento_responsavel"])):
                sugestao = "idoso"
                print("Responsavel com 60 anos ou mais: prioridade de idoso sugerida.")
    resp = perguntar("Prioridade legal (i = idoso, g = gestante, d = pessoa com deficiencia, "
                     "Enter = %s): " % (sugestao or "nenhuma")).lower()
    prioridade = {"i": "idoso", "g": "gestante", "d": "deficiencia", "": sugestao}.get(resp)
    if prioridade is None:
        print("Prioridade invalida; chegada nao registrada.")
        return
    ficha = fa.chegar(estado["fila"], pessoa, prioridade)
    print("Chegada %d registrada as %s (%s)."
          % (ficha["ordem"], ficha["hora_chegada"], "fila prioritaria" if prioridade else "fila geral"))


def mostrar_fila(fila):
    fichas = fa.aguardando(fila)
    if not fichas:
        print("Fila vazia.")
        return
    print("Ordem de chamada (prioritarios primeiro, cada grupo por ordem de chegada):")
    for i, f in enumerate(fichas, 1):
        print("  %2d. %-45s chegada %d as %s  %s"
              % (i, f["pessoa"], f["ordem"], f["hora_chegada"],
                 fa.PRIORIDADES[f["prioridade"]] if f["prioridade"] else ""))


def opcao_sessao(estado):
    if not exige_base(estado):
        return
    sessao = estado["sessao"]
    while True:
        print()
        print("SESSAO DE LANCAMENTO DE PRESENCA - %d lancamento(s)" % len(ss.lancamentos(sessao)))
        print("1 - Lancar presenca")
        print("2 - Desfazer ultimo lancamento")
        print("3 - Refazer")
        print("4 - Ver lancamentos da sessao")
        print("0 - Voltar")
        op = perguntar("Opcao: ")
        if op == "0":
            return
        if op == "1":
            lancar_presenca(estado)
        elif op == "2":
            item = ss.desfazer(sessao)
            print("Nada para desfazer." if item is None else "Desfeito: %s" % descrever(item))
        elif op == "3":
            item = ss.refazer(sessao)
            print("Nada para refazer." if item is None else "Refeito: %s" % descrever(item))
        elif op == "4":
            itens = ss.lancamentos(sessao)
            if not itens:
                print("Nenhum lancamento valendo nesta sessao.")
            for i, item in enumerate(itens, 1):
                print("  %2d. %s" % (i, descrever(item)))
            print("Os lancamentos ficam na memoria do componente; o registro definitivo e feito no banco (RF-01).")
        else:
            print("Opcao invalida.")


def descrever(item):
    return "%s na %s em %s: %s (lancado as %s)" % (
        item["id_participante"], item["id_oficina"], item["data_encontro"], item["presenca"],
        item["registrado_em"][11:])


def lancar_presenca(estado):
    participante = normalizar_codigo(perguntar("Participante (codigo): "), "P")
    if not participante or not buscar_no_indice(estado["por_codigo"], participante):
        print("Participante inexistente; nada lancado.")
        return
    oficina = normalizar_codigo(perguntar("Oficina (ex.: OF06): "), "OF")
    if not oficina or not buscar_no_indice(estado["oficinas"], oficina):
        print("Oficina inexistente; nada lancado.")
        return
    dia = normalizar_data(perguntar("Data do encontro (dd/mm/aaaa): "))
    if dia is None:
        print("Data nao reconhecida; nada lancado.")
        return
    if (participante, oficina, dia.isoformat()) in estado["ja_lancados"]:
        print("RN-03: ja existe registro de %s na %s em %s na base; nada lancado."
              % (participante, oficina, dia.strftime("%d/%m/%Y")))
        return
    p = buscar_no_indice(estado["por_codigo"], participante)[0]
    desligado = normalizar_data(p["data_desligamento"])
    if desligado and dia >= desligado:
        print("RN-04: participante desligado em %s; nada lancado." % desligado.strftime("%d/%m/%Y"))
        return
    marca = perguntar("Presenca (p = presente, f = falta, j = justificada): ").lower()
    try:
        item = ss.lancar(estado["sessao"], participante, oficina, dia, PRESENCA_CURTA.get(marca, marca))
    except ValueError as erro:
        print("Nada lancado: %s" % erro)
        return
    print("Lancado: %s - %s" % (p["nome"], descrever(item)))


def opcao_resumo(estado):
    if exige_base(estado):
        print(consultas.resumo_trimestral(estado["base"]))


def opcao_perguntas(estado):
    if not exige_base(estado):
        return
    for codigo, pergunta, _ in consultas.PERGUNTAS:
        print("  %s  %s" % (codigo, pergunta))
    resp = perguntar("Numero da pergunta (1 a 10) ou T para todas: ").upper()
    if resp == "T":
        escolhidas = [c for c, _, _ in consultas.PERGUNTAS]
    elif resp.isdigit() and 1 <= int(resp) <= 10:
        escolhidas = ["PN-%02d" % int(resp)]
    else:
        print("Opcao invalida.")
        return
    print("Periodo de referencia: %s a %s" % (consultas.INICIO.strftime("%d/%m/%Y"),
                                              consultas.FIM.strftime("%d/%m/%Y")))
    for codigo in escolhidas:
        print()
        print(consultas.responder(codigo, estado["base"]))


OPCOES = {
    "1": ("Carregar registros brutos (gera dados/tratados)", opcao_carregar),
    "2": ("Conferir qualidade dos dados carregados", opcao_qualidade),
    "3": ("Buscar participante (codigo ou nome)", opcao_buscar),
    "4": ("Historico de um participante", opcao_historico),
    "5": ("Medir desempenho das buscas", opcao_medir),
    "6": ("Fila de atendimento da assistente social", opcao_fila),
    "7": ("Sessao de lancamento de presenca (desfazer/refazer)", opcao_sessao),
    "8": ("Resumo trimestral", opcao_resumo),
    "9": ("Perguntas de negocio (PN-01 a PN-10)", opcao_perguntas),
}


def menu():
    print()
    print("=" * 60)
    print("COMPONENTE DE ORGANIZACAO E RECUPERACAO - INSTITUTO SEMEAR")
    print("=" * 60)
    for chave_op, (texto, _) in OPCOES.items():
        print("%s - %s" % (chave_op, texto))
    print("0 - Sair")
    return perguntar("Opcao: ")


def main():
    estado = {"base": None, "fila": fa.nova_fila(), "sessao": ss.nova_sessao()}
    if not montar_estado(estado):
        print("Aviso: dados/tratados ainda nao existe. Use a opcao 1 para gerar.")
    while True:
        opcao = menu()
        if opcao == "0":
            print("Ate logo.")
            return
        if opcao in OPCOES:
            OPCOES[opcao][1](estado)
        else:
            print("Opcao invalida.")


if __name__ == "__main__":
    main()
