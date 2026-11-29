#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gera os diagramas de modelagem do ciclo 3 do Projeto Integrador SIRCA (Instituto Semear).

Usa apenas a biblioteca padrão do Python. Cada diagrama é desenhado com coordenadas
explícitas e gravado como SVG nesta mesma pasta:

    fig1_casos_de_uso.svg          UML 2.5 - casos de uso
    fig2_classes_conceituais.svg   UML 2.5 - classes do domínio (modelo conceitual)
    fig3_atividades_lancamento.svg UML 2.5 - atividades (lançamento de presença)
    fig5_bpmn_pretendido.svg       BPMN 2.0 - processo pretendido (to-be)
    fig6_modelo_logico.svg         modelo lógico relacional (pé de galinha)

Uso:
    python3 gerar_diagramas.py           # grava os SVG
    python3 gerar_diagramas.py --png     # grava os SVG e um PNG de conferência de cada
                                         # (precisa do Google Chrome instalado no macOS)
"""

import math
import os
import subprocess
import sys
import tempfile
import unicodedata
from xml.sax.saxutils import escape

PASTA = os.path.dirname(os.path.abspath(__file__))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

FONTE = "Arial, Helvetica, sans-serif"
TINTA = "#222"          # traço e texto
CINZA = "#f4f5f7"       # preenchimento neutro
AZUL = "#eef3fa"        # preenchimento azul muito claro
AZUL_NOVA = "#e2ebf7"   # tarefa nova no BPMN (um tom acima, para continuar visível em P&B)
ETIQUETA = "#e3e5e9"    # etiqueta de regra no diagrama de atividades
TRACO = 1.4


# ---------------------------------------------------------------------------
# Medida aproximada de texto (larguras da Arial em milésimos de em)
# ---------------------------------------------------------------------------
_LARG = {}
for _c, _w in zip("abcdefghijklmnopqrstuvwxyz",
                  [556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833,
                   556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500]):
    _LARG[_c] = _w
for _c, _w in zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                  [667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833,
                   722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611]):
    _LARG[_c] = _w
for _c in "0123456789":
    _LARG[_c] = 556
_LARG.update({" ": 278, "!": 278, '"': 355, "%": 889, "&": 667, "'": 191, "(": 333,
              ")": 333, "*": 389, "+": 584, ",": 278, "-": 333, ".": 278, "/": 278,
              ":": 278, ";": 278, "<": 584, "=": 584, ">": 584, "?": 556, "[": 278,
              "]": 278, "_": 556, "{": 334, "|": 260, "}": 334, "«": 556, "»": 556,
              "—": 1000, "–": 556, "º": 365, "ª": 370, "°": 400})


def largura(txt, tam=13, negrito=False):
    """Largura estimada (px) de uma linha de texto em Arial."""
    total = 0
    for ch in txt:
        if ch not in _LARG:
            ch = unicodedata.normalize("NFD", ch)[0]
        total += _LARG.get(ch, 600)
    return total * tam / 1000 * (1.07 if negrito else 1.0)


def quebrar(txt, maxw, tam=13):
    """Quebra um texto em linhas de no máximo maxw px."""
    linhas, atual = [], ""
    for palavra in txt.split():
        teste = (atual + " " + palavra).strip()
        if not atual or largura(teste, tam) <= maxw:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def n(v):
    """Formata número para o SVG (no máximo 1 casa decimal)."""
    s = "%.1f" % v
    return s[:-2] if s.endswith(".0") else s


# ---------------------------------------------------------------------------
# Escritor de SVG
# ---------------------------------------------------------------------------
class Svg:
    def __init__(self, w, h, titulo):
        self.w, self.h, self.titulo = w, h, titulo
        self.el = []
        self.texto(w / 2, 34, titulo, tam=18, peso="bold")

    @staticmethod
    def _estilo(fill="none", stroke=TINTA, sw=TRACO, dash=None):
        s = f'fill="{fill}" stroke="{stroke}" stroke-width="{n(sw)}"'
        if dash:
            s += f' stroke-dasharray="{dash}"'
        return s

    def ret(self, x, y, w, h, rx=0, fill="#fff", stroke=TINTA, sw=TRACO, dash=None):
        r = f' rx="{n(rx)}"' if rx else ""
        self.el.append(f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}"{r} '
                       f'{self._estilo(fill, stroke, sw, dash)}/>')

    def linha(self, x1, y1, x2, y2, sw=TRACO, dash=None, seta=None, stroke=TINTA):
        self.poli([(x1, y1), (x2, y2)], sw=sw, dash=dash, seta=seta, stroke=stroke)

    def poli(self, pts, sw=TRACO, dash=None, seta=None, stroke=TINTA, fill="none"):
        pts = list(pts)
        if seta == "seta-cheia":
            # recua o fim da linha para a ponta do triângulo cheio ficar limpa
            (xa, ya), (xb, yb) = pts[-2], pts[-1]
            d = math.hypot(xb - xa, yb - ya) or 1
            pts[-1] = (xb - (xb - xa) / d * 6, yb - (yb - ya) / d * 6)
        p = " ".join(f"{n(x)},{n(y)}" for x, y in pts)
        m = f' marker-end="url(#{seta})"' if seta else ""
        self.el.append(f'<polyline points="{p}" {self._estilo(fill, stroke, sw, dash)} '
                       f'stroke-linejoin="round"{m}/>')

    def poligono(self, pts, fill="#fff", stroke=TINTA, sw=TRACO):
        p = " ".join(f"{n(x)},{n(y)}" for x, y in pts)
        self.el.append(f'<polygon points="{p}" {self._estilo(fill, stroke, sw)}/>')

    def circ(self, cx, cy, r, fill="#fff", stroke=TINTA, sw=TRACO):
        self.el.append(f'<circle cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}" '
                       f'{self._estilo(fill, stroke, sw)}/>')

    def elipse(self, cx, cy, rx, ry, fill="#fff", stroke=TINTA, sw=TRACO):
        self.el.append(f'<ellipse cx="{n(cx)}" cy="{n(cy)}" rx="{n(rx)}" ry="{n(ry)}" '
                       f'{self._estilo(fill, stroke, sw)}/>')

    def caminho(self, d, fill="none", stroke=TINTA, sw=TRACO, dash=None):
        self.el.append(f'<path d="{d}" {self._estilo(fill, stroke, sw, dash)} '
                       f'stroke-linejoin="round"/>')

    def texto(self, x, y, txt, tam=13, ancora="middle", peso="normal", italico=False,
              cor=TINTA, entre=None, valign="middle", halo=False, rot=None):
        """Texto de uma ou várias linhas ("\\n"). valign: middle, top ou bottom em relação a y."""
        linhas = txt.split("\n") if isinstance(txt, str) else list(txt)
        entre = entre or round(tam * 1.25)
        k = len(linhas)
        if valign == "middle":
            y0 = y - (k - 1) * entre / 2 + tam * 0.35
        elif valign == "top":
            y0 = y + tam * 0.8
        else:  # bottom
            y0 = y - (k - 1) * entre - tam * 0.22
        negrito = peso == "bold"
        if halo:
            wmax = max(largura(l, tam, negrito) for l in linhas) + 6
            if ancora == "middle":
                hx = x - wmax / 2
            elif ancora == "start":
                hx = x - 3
            else:
                hx = x - wmax + 3
            self.ret(hx, y0 - tam * 0.85, wmax, (k - 1) * entre + tam * 1.15,
                     fill="#fff", stroke="none", sw=0)
        attrs = f'font-size="{tam}" text-anchor="{ancora}" fill="{cor}"'
        if negrito:
            attrs += ' font-weight="bold"'
        if italico:
            attrs += ' font-style="italic"'
        if rot is not None:
            attrs += f' transform="rotate({rot} {n(x)} {n(y)})"'
        if k == 1:
            self.el.append(f'<text x="{n(x)}" y="{n(y0)}" {attrs}>{escape(linhas[0])}</text>')
        else:
            spans = "".join(f'<tspan x="{n(x)}" y="{n(y0 + i * entre)}">{escape(l)}</tspan>'
                            for i, l in enumerate(linhas))
            self.el.append(f'<text {attrs}>{spans}</text>')

    def salvar(self, nome):
        defs = (
            '<defs>'
            # UML: seta aberta (dependência «include»/«extend», fluxo de controle)
            '<marker id="seta-aberta" viewBox="0 0 14 14" refX="13" refY="7" markerWidth="14" '
            'markerHeight="14" markerUnits="userSpaceOnUse" orient="auto">'
            f'<path d="M1,1.5 L13,7 L1,12.5" fill="none" stroke="{TINTA}" stroke-width="1.4"/>'
            '</marker>'
            # BPMN: fluxo de sequência (triângulo cheio)
            '<marker id="seta-cheia" viewBox="0 0 12 10" refX="6" refY="5" markerWidth="12" '
            'markerHeight="10" markerUnits="userSpaceOnUse" orient="auto">'
            f'<path d="M0,0 L12,5 L0,10 Z" fill="{TINTA}"/>'
            '</marker>'
            # BPMN: associação de dados (seta aberta pequena)
            '<marker id="seta-dados" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" '
            'markerHeight="12" markerUnits="userSpaceOnUse" orient="auto">'
            f'<path d="M1,1 L11,6 L1,11" fill="none" stroke="{TINTA}" stroke-width="1.2"/>'
            '</marker>'
            '</defs>'
        )
        corpo = "\n".join(self.el)
        svg = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" font-family="{FONTE}">\n'
            f'<title>{escape(self.titulo)}</title>\n{defs}\n'
            f'<rect x="0" y="0" width="{self.w}" height="{self.h}" fill="#fff"/>\n'
            f'{corpo}\n</svg>\n'
        )
        caminho = os.path.join(PASTA, nome)
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(svg)
        return caminho, self.w, self.h


# ---------------------------------------------------------------------------
# Elementos reutilizados
# ---------------------------------------------------------------------------
def nota(s, x, y, w, linhas, tam=13, fill=CINZA):
    """Nota UML: retângulo com canto superior direito dobrado."""
    if isinstance(linhas, str):
        linhas = linhas.split("\n")
    lh, pad, dobra = 16, 8, 12
    h = len(linhas) * lh + 2 * pad
    s.caminho(f"M{n(x)},{n(y)} H{n(x + w - dobra)} L{n(x + w)},{n(y + dobra)} "
              f"V{n(y + h)} H{n(x)} Z", fill=fill)
    s.caminho(f"M{n(x + w - dobra)},{n(y)} V{n(y + dobra)} H{n(x + w)}", sw=1.1)
    for i, l in enumerate(linhas):
        s.texto(x + 10, y + pad + lh / 2 + i * lh, l, tam=tam, ancora="start")
    return dict(x=x, y=y, w=w, h=h)


def tracejada(s, x1, y1, x2, y2):
    """Ligação de nota (linha tracejada sem seta)."""
    s.linha(x1, y1, x2, y2, sw=1.1, dash="5 4")


# ===========================================================================
# Figura 1 - Diagrama de casos de uso
# ===========================================================================
def ator(s, x, y, nome):
    s.circ(x, y - 40, 11)
    s.linha(x, y - 29, x, y + 4)
    s.linha(x - 20, y - 17, x + 20, y - 17)
    s.linha(x, y + 4, x - 15, y + 32)
    s.linha(x, y + 4, x + 15, y + 32)
    s.texto(x, y + 40, nome, tam=14, valign="top", entre=17)


def borda_elipse(e, px, py):
    cx, cy, rx, ry = e
    dx, dy = px - cx, py - cy
    t = 1 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    return cx + dx * t, cy + dy * t


def fig1():
    W, H = 1260, 900
    s = Svg(W, H, "SIRCA — Diagrama de casos de uso")

    bx0, by0, bx1, by1 = 182, 62, 1078, 882
    s.ret(bx0, by0, bx1 - bx0, by1 - by0, fill="#fff", sw=1.5)
    s.texto((bx0 + bx1) / 2, by0 + 24,
            "SIRCA — Sistema de Registro e Comprovação de Atendimentos", tam=15, peso="bold")

    L, M, R = 330, 630, 930
    RX = 118
    casos = {
        "uc1": (L, 235, "Registrar presença em\noficina (RF-01)"),
        "uc2": (M, 140, "Desfazer ou refazer o\núltimo lançamento (RF-02)"),
        "uc3": (M, 235, "Recusar participante ou\noficina inexistente (RF-07)"),
        "uc4": (M, 330, "Registrar quem lançou\ne quando (RF-10)"),
        "uc13": (R, 140, "Manter fila de atendimento\ncom prioridade legal (RF-03)"),
        "uc10": (R, 300, "Cadastrar oficina\n(RF-14)"),
        "uc11": (R, 385, "Responder às dez perguntas\nde negócio (RF-08)"),
        "uc12": (R, 470, "Emitir resumo trimestral com\ncritério de contagem (RF-09)"),
        "uc5": (L, 470, "Realizar carga inicial com\nrelatório de rejeições\n(RF-12 / RNF-01)"),
        "uc7": (M, 580, "Localizar participante\npelo nome (RF-05)"),
        "uc6": (L, 690, "Cadastrar participante\nvinculado a família (RF-13)"),
        "uc9": (R, 700, "Recuperar histórico de\natendimento (RF-11)"),
        "uc8": (R, 830, "Localizar participante\npelo código (RF-04)"),
    }
    e = {}
    for k, (cx, cy, txt) in casos.items():
        linhas = txt.split("\n")
        ry = 31 if len(linhas) <= 2 else 39
        rx = max(RX, max(largura(l) for l in linhas) / 2 / 0.86 + 6)
        e[k] = (cx, cy, rx, ry)

    atores = {
        "edu": (88, 235, "Educador social"),
        "aux": (88, 580, "Auxiliar\nadministrativo"),
        "ass": (1172, 140, "Assistente social"),
        "coo": (1172, 580, "Coordenação"),
    }

    # associações ator-caso (linhas sem seta), partindo da mão do ator para a lateral do caso
    def assoc(a, k):
        ax, ay, _ = atores[a]
        cx, cy, rx, ry = e[k]
        if cx > ax:
            s.linha(ax + 24, ay - 12, cx - rx, cy)
        else:
            s.linha(ax - 24, ay - 12, cx + rx, cy)

    for a, k in [("edu", "uc1"), ("aux", "uc5"), ("aux", "uc6"), ("aux", "uc7"),
                 ("coo", "uc7"), ("coo", "uc8"), ("coo", "uc9"), ("coo", "uc10"),
                 ("coo", "uc11"), ("coo", "uc12"), ("ass", "uc13")]:
        assoc(a, k)

    # dependências «include» / «extend» (tracejadas, seta aberta)
    def dep(origem, destino, rotulo, pos):
        a, b = e[origem], e[destino]
        x1, y1 = borda_elipse(a, b[0], b[1])
        x2, y2 = borda_elipse(b, a[0], a[1])
        s.linha(x1, y1, x2, y2, dash="7 4", seta="seta-aberta")
        s.texto(pos[0], pos[1], rotulo, tam=13, ancora=pos[2] if len(pos) > 2 else "middle",
                halo=True)

    dep("uc1", "uc3", "«include»", (L + RX + 32, 224))
    dep("uc1", "uc4", "«include»", (470, 305))
    dep("uc2", "uc1", "«extend»", (478, 170))
    dep("uc6", "uc7", "«include»", (468, 632))
    dep("uc9", "uc8", "«include»", (R + 8, 766, "start"))

    for k, (cx, cy, txt) in casos.items():
        _, _, rx, ry = e[k]
        s.elipse(cx, cy, rx, ry, fill=AZUL)
        s.texto(cx, cy, txt, tam=13, entre=16)

    for a, (x, y, nome) in atores.items():
        ator(s, x, y, nome)
    return s.salvar("fig1_casos_de_uso.svg")


# ===========================================================================
# Figura 2 - Diagrama de classes conceitual
# ===========================================================================
def classe(s, x, y, w, nome, attrs):
    hc, la = 30, 18
    h = hc + len(attrs) * la + 12
    s.ret(x, y, w, h, fill="#fff")
    s.ret(x, y, w, hc, fill=AZUL)
    s.texto(x + w / 2, y + hc / 2, nome, tam=15, peso="bold")
    for i, a in enumerate(attrs):
        recuo = 14 if a.startswith(" ") else 0   # continuação de um atributo longo
        s.texto(x + 10 + recuo, y + hc + 6 + la * i + la / 2, a.strip(), ancora="start")
    return dict(x=x, y=y, w=w, h=h, b=y + h, r=x + w)


def seta_leitura(s, x, y, d, t=5):
    """Triângulo cheio que indica o sentido de leitura do nome da associação."""
    pts = {"d": [(x - t, y - t), (x + t, y), (x - t, y + t)],
           "e": [(x + t, y - t), (x - t, y), (x + t, y + t)],
           "b": [(x - t, y - t), (x + t, y - t), (x, y + t)],
           "c": [(x - t, y + t), (x + t, y + t), (x, y - t)]}[d]
    s.poligono(pts, fill=TINTA, stroke="none", sw=0)


def nome_assoc(s, x, y, nome, d, ancora="middle"):
    """Nome da associação seguido do triângulo de leitura; o conjunto respeita a âncora."""
    w = largura(nome, 13) + 14          # texto + espaço + triângulo
    x0 = {"start": x, "middle": x - w / 2, "end": x - w}[ancora]
    s.texto(x0, y, nome, tam=13, ancora="start")
    seta_leitura(s, x0 + w - 5, y, d)


def fig2():
    W, H = 1200, 880
    s = Svg(W, H, "SIRCA — Diagrama de classes conceitual")

    fam = classe(s, 40, 80, 270, "Família",
                 ["código", "responsável", "bairro", "nº de dependentes", "renda familiar",
                  "situação {ativo, inativo, desligado}"])
    par = classe(s, 450, 80, 300, "Participante",
                 ["código", "nome", "data de nascimento", "data de entrada",
                  "situação {ativo, desligado, transferido}", "data de desligamento"])
    enc = classe(s, 890, 80, 260, "Encaminhamento",
                 ["data", "serviço", "órgão", "situação", "retorno"])
    fre = classe(s, 450, 380, 300, "Frequência",
                 ["data do encontro", "presença {presente, falta, justificada}", "registrado em"])
    ofi = classe(s, 890, 350, 260, "Oficina",
                 ["código", "nome", "dia da semana", "horário", "sala", "vagas"])
    pro = classe(s, 660, 640, 260, "Profissional", ["código", "nome", "função"])
    fila = classe(s, 40, 620, 330, "Atendimento na fila",
                  ["pessoa", "prioridade legal {idoso, gestante,",
                   "  pessoa com deficiência, nenhuma}", "ordem de chegada"])
    doa = classe(s, 980, 640, 180, "Doação",
                 ["data", "doador", "tipo", "item", "quantidade", "valor estimado"])

    # Família 1 — possui — 1..* Participante
    y = 150
    s.linha(fam["r"], y, par["x"], y)
    nome_assoc(s, (fam["r"] + par["x"]) / 2, y - 12, "possui", "d")
    s.texto(fam["r"] + 8, y + 14, "1", ancora="start")
    s.texto(par["x"] - 8, y + 14, "1..*", ancora="end")

    # Participante 1 — recebe — 0..* Encaminhamento
    s.linha(par["r"], y, enc["x"], y)
    nome_assoc(s, (par["r"] + enc["x"]) / 2, y - 12, "recebe", "d")
    s.texto(par["r"] + 8, y + 14, "1", ancora="start")
    s.texto(enc["x"] - 8, y + 14, "0..*", ancora="end")

    # Participante 1 — tem — 0..* Frequência
    x = 600
    s.linha(x, par["b"], x, fre["y"])
    nome_assoc(s, x + 10, (par["b"] + fre["y"]) / 2, "tem", "b", ancora="start")
    s.texto(x - 8, par["b"] + 14, "1", ancora="end")
    s.texto(x - 8, fre["y"] - 12, "0..*", ancora="end")

    # Oficina 1 — registra — 0..* Frequência
    y = 420
    s.linha(ofi["x"], y, fre["r"], y)
    nome_assoc(s, (ofi["x"] + fre["r"]) / 2, y - 12, "registra", "e")
    s.texto(ofi["x"] - 8, y + 14, "1", ancora="end")
    s.texto(fre["r"] + 8, y + 14, "0..*", ancora="start")

    # Profissional 0..1 — lança — 0..* Frequência
    x = 700
    s.linha(x, pro["y"], x, fre["b"])
    nome_assoc(s, x + 10, (pro["y"] + fre["b"]) / 2, "lança", "c", ancora="start")
    s.texto(x - 8, pro["y"] - 12, "0..1", ancora="end")
    s.texto(x - 8, fre["b"] + 14, "0..*", ancora="end")

    # Profissional 1 — conduz — 0..* Oficina
    x = 900
    s.linha(x, pro["y"], x, ofi["b"])
    nome_assoc(s, x + 10, (pro["y"] + ofi["b"]) / 2, "conduz", "c", ancora="start")
    s.texto(x - 8, pro["y"] - 12, "1", ancora="end")
    s.texto(x - 8, ofi["b"] + 14, "0..*", ancora="end")

    # notas de restrição da Frequência
    n1 = nota(s, 60, 345, 270, ["{RN-03: no máximo uma por", "participante, oficina e data}"])
    n2 = nota(s, 60, 440, 270, ["{RN-04: não existe a partir da", "data de desligamento}"])
    tracejada(s, n1["x"] + n1["w"], n1["y"] + n1["h"] / 2, fre["x"], fre["y"] + 40)
    tracejada(s, n2["x"] + n2["w"], n2["y"] + n2["h"] / 2, fre["x"], fre["y"] + 74)

    # nota do Atendimento na fila
    n3 = nota(s, 40, 772, 330, ["Mantida pelo componente durante o atendimento;",
                                "não é gravada no banco (RF-03, RN-06)"])
    tracejada(s, fila["x"] + 165, fila["b"], n3["x"] + 165, n3["y"])

    # nota da Doação
    n4 = nota(s, 958, 820, 224, ["destino registrado como texto"])
    tracejada(s, doa["x"] + 90, doa["b"], doa["x"] + 90, n4["y"])
    return s.salvar("fig2_classes_conceituais.svg")


# ===========================================================================
# Figura 3 - Diagrama de atividades: lançamento de presença
# ===========================================================================
def acao(s, cx, cy, w, h, txt):
    s.ret(cx - w / 2, cy - h / 2, w, h, rx=12, fill=AZUL)
    s.texto(cx, cy, txt, tam=13, entre=16)
    return dict(l=cx - w / 2, r=cx + w / 2, t=cy - h / 2, b=cy + h / 2, x=cx, y=cy)


D = 15  # meia diagonal do losango de decisão/junção


def losango(s, cx, cy):
    s.poligono([(cx, cy - D), (cx + D, cy), (cx, cy + D), (cx - D, cy)])


def etiqueta(s, x, y, txt, ancora="end"):
    """Etiqueta pequena (retângulo cinza) com o código da regra."""
    w = largura(txt, 12, True) + 10
    x0 = x - w if ancora == "end" else (x - w / 2 if ancora == "middle" else x)
    s.ret(x0, y - 9, w, 18, rx=2, fill=ETIQUETA, stroke="#555", sw=0.8)
    s.texto(x0 + w / 2, y, txt, tam=12, peso="bold")


def inicial(s, cx, cy):
    s.circ(cx, cy, 10, fill=TINTA, stroke=TINTA)


def final(s, cx, cy):
    s.circ(cx, cy, 12, fill="#fff")
    s.circ(cx, cy, 7, fill=TINTA, stroke=TINTA)


def fig3():
    W, H = 920, 1300
    s = Svg(W, H, "SIRCA — Diagrama de atividades: lançamento de presença")

    x0, xm, x1 = 20, 400, 900
    y0, yh, y1 = 58, 94, H - 18
    s.ret(x0, y0, x1 - x0, y1 - y0, fill="#fff", sw=1.5)
    s.ret(x0, y0, x1 - x0, yh - y0, fill=CINZA, sw=1.5)
    s.linha(xm, y0, xm, y1, sw=1.5)
    s.texto((x0 + xm) / 2, (y0 + yh) / 2, "Educador social", tam=15, peso="bold")
    s.texto((xm + x1) / 2, (y0 + yh) / 2, "SIRCA (componente e banco)", tam=15, peso="bold")

    EX, SX, RX, RX2 = 210, 610, 785, 862
    seta = "seta-aberta"

    def guarda(x, y, txt, ancora="start"):
        s.texto(x, y, txt, tam=13, ancora=ancora)

    def pergunta(cx, cy, txt, regra=None, lado="esq"):
        """Pergunta da decisão à esquerda do losango, com a etiqueta da regra acima."""
        linhas = txt.split("\n")
        xt = cx - D - 10
        s.texto(xt, cy, txt, tam=13, ancora="end", entre=16)
        if regra:
            topo = cy - (len(linhas) - 1) * 8 - 9
            etiqueta(s, xt, topo - 13, regra)

    # --- início e oficina -------------------------------------------------
    yi, ya1, yd1 = 128, 190, 268
    inicial(s, EX, yi)
    a1 = acao(s, EX, ya1, 200, 46, "Informar oficina e\ndata do encontro")
    s.linha(EX, yi + 10, EX, a1["t"], seta=seta)
    losango(s, SX, yd1)
    s.poli([(a1["r"], ya1), (SX, ya1), (SX, yd1 - D)], seta=seta)
    pergunta(SX, yd1, "Oficina cadastrada?", "RF-07")

    a2 = acao(s, RX, yd1, 162, 62, "Recusar e informar a\noficina inexistente\n(RF-07)")
    s.linha(SX + D, yd1, a2["l"], yd1, seta=seta)
    guarda(SX + D + 8, yd1 - 8, "[não]")
    yf1 = 340
    s.linha(RX, a2["b"], RX, yf1 - 12, seta=seta)
    final(s, RX, yf1)

    # --- junção principal ---------------------------------------------------
    ym1 = 382
    losango(s, EX, ym1)
    s.poli([(SX, yd1 + D), (SX, 318), (EX, 318), (EX, ym1 - D)], seta=seta)
    guarda(SX + 8, yd1 + D + 14, "[sim]")

    ya3 = 450
    a3 = acao(s, EX, ya3, 210, 46, "Informar código do\nparticipante e a marca")
    s.linha(EX, ym1 + D, EX, a3["t"], seta=seta)

    # --- validações no SIRCA -----------------------------------------------
    yd = [530, 620, 710, 800]
    perguntas = [("Participante cadastrado?", "RF-07", "[não]", "[sim]"),
                 ("Desligado na data do\nencontro?", "RN-04", "[sim]", "[não]"),
                 ("Marca é presente, falta\nou justificada?", "RN-01", "[não]", "[sim]"),
                 ("Já existe registro do\nparticipante nesta\noficina e data?", "RN-03",
                  "[sim]", "[não]")]
    s.poli([(a3["r"], ya3), (SX, ya3), (SX, yd[0] - D)], seta=seta)
    for i, (yy, (txt, regra, recusa, segue)) in enumerate(zip(yd, perguntas)):
        losango(s, SX, yy)
        pergunta(SX, yy, txt, regra)
        guarda(SX + D + 8, yy - 8, recusa)
        guarda(SX + 8, yy + D + 14, segue)
        if i < 3:
            s.linha(SX, yy + D, SX, yd[i + 1] - D, seta=seta)

    # junções das recusas e ação de recusa
    ymr = yd[0]
    losango(s, RX, ymr)                       # recebe D1 (esq), D2 (baixo), MR2 (dir)
    losango(s, RX2, yd[2])                    # recebe D3 (esq) e D4 (baixo)
    s.linha(SX + D, yd[0], RX - D, ymr, seta=seta)
    s.poli([(SX + D, yd[1]), (RX, yd[1]), (RX, ymr + D)], seta=seta)
    s.linha(SX + D, yd[2], RX2 - D, yd[2], seta=seta)
    s.poli([(SX + D, yd[3]), (RX2, yd[3]), (RX2, yd[2] + D)], seta=seta)
    s.poli([(RX2, yd[2] - D), (RX2, ymr), (RX + D, ymr)], seta=seta)

    ar = acao(s, RX, 452, 150, 46, "Recusar e explicar\no motivo")
    s.linha(RX, ymr - D, RX, ar["b"], seta=seta)
    s.poli([(RX, ar["t"]), (RX, ym1), (EX + D, ym1)], seta=seta)

    # --- gravação ------------------------------------------------------------
    ya4, ya5 = 885, 960
    a4 = acao(s, SX, ya4, 220, 46, "Gravar presença com quem\nlançou e quando (RF-10)")
    s.linha(SX, yd[3] + D, SX, a4["t"], seta=seta)
    a5 = acao(s, SX, ya5, 220, 46, "Guardar o lançamento na\npilha de desfazer (RF-02)")
    s.linha(SX, a4["b"], SX, a5["t"], seta=seta)

    # --- desfazer --------------------------------------------------------------
    yd6 = 1040
    losango(s, EX, yd6)
    s.poli([(a5["l"], ya5), (EX, ya5), (EX, yd6 - D)], seta=seta)
    pergunta(EX, yd6, "Desfazer o último?", "RF-02")
    a6 = acao(s, SX, yd6, 220, 62,
              "Remover o último lançamento\ne guardá-lo na pilha de\nrefazer (RF-02)")
    s.linha(EX + D, yd6, a6["l"], yd6, seta=seta)
    guarda(EX + D + 8, yd6 - 8, "[sim]")

    ym3 = 1120
    losango(s, EX, ym3)
    s.linha(EX, yd6 + D, EX, ym3 - D, seta=seta)
    guarda(EX + 8, yd6 + D + 14, "[não]")
    s.poli([(SX, a6["b"]), (SX, ym3), (EX + D, ym3)], seta=seta)

    # --- outro participante ----------------------------------------------------
    yd7 = 1195
    losango(s, EX, yd7)
    s.linha(EX, ym3 + D, EX, yd7 - D, seta=seta)
    s.texto(EX - D - 10, yd7 - 22, "Há outro participante?", ancora="end")
    s.poli([(EX - D, yd7), (40, yd7), (40, ym1), (EX - D, ym1)], seta=seta)
    guarda(EX - D - 8, yd7 + 18, "[sim]", ancora="end")
    a7 = acao(s, SX, yd7, 190, 40, "Exibir resumo da sessão")
    s.linha(EX + D, yd7, a7["l"], yd7, seta=seta)
    guarda(EX + D + 8, yd7 - 8, "[não]")
    yf2 = 1255
    s.linha(SX, a7["b"], SX, yf2 - 12, seta=seta)
    final(s, SX, yf2)
    return s.salvar("fig3_atividades_lancamento.svg")


# ===========================================================================
# Figura 5 - BPMN do processo pretendido
# ===========================================================================
def tarefa(s, cx, cy, w, h, txt, nova):
    s.ret(cx - w / 2, cy - h / 2, w, h, rx=10, fill=AZUL_NOVA if nova else "#fff")
    s.texto(cx, cy, txt, tam=13, entre=15.5)
    return dict(l=cx - w / 2, r=cx + w / 2, t=cy - h / 2, b=cy + h / 2, x=cx, y=cy)


G = 22  # meia diagonal do gateway


def gateway(s, cx, cy, rotulo=None, pos="cima"):
    s.poligono([(cx, cy - G), (cx + G, cy), (cx, cy + G), (cx - G, cy)])
    k = 7.5
    s.linha(cx - k, cy - k, cx + k, cy + k, sw=3)
    s.linha(cx - k, cy + k, cx + k, cy - k, sw=3)
    if rotulo:
        if pos == "cima":
            s.texto(cx, cy - G - 6, rotulo, valign="bottom", entre=15)
        elif pos == "cima-esq":
            s.texto(cx - 10, cy - G - 4, rotulo, ancora="end", valign="bottom", entre=15)


R_EV = 17


def evento_inicio(s, cx, cy, rotulo, pos="baixo"):
    s.circ(cx, cy, R_EV, sw=1.5)
    if pos == "baixo":
        s.texto(cx, cy + R_EV + 5, rotulo, valign="top", entre=15)


def evento_fim(s, cx, cy, rotulo, pos="baixo"):
    s.circ(cx, cy, R_EV, sw=4)
    if pos == "baixo":
        s.texto(cx, cy + R_EV + 6, rotulo, valign="top", entre=15)


def evento_tempo(s, cx, cy, rotulo):
    s.circ(cx, cy, R_EV, sw=1.4)
    s.circ(cx, cy, R_EV - 3.5, sw=1.2)
    s.circ(cx, cy, 9, sw=1.2)
    for i in range(12):
        a = i * math.pi / 6
        s.linha(cx + 7 * math.cos(a), cy + 7 * math.sin(a),
                cx + 9 * math.cos(a), cy + 9 * math.sin(a), sw=0.9)
    s.linha(cx, cy, cx, cy - 6.5, sw=1.2)
    s.linha(cx, cy, cx + 4.5, cy + 1.5, sw=1.2)
    s.texto(cx, cy - R_EV - 6, rotulo, valign="bottom", entre=15)


def repositorio(s, cx, cy, w, h, rotulo):
    """Data store BPMN (cilindro)."""
    rx, ry = w / 2, 7
    x0, x1, yt, yb = cx - rx, cx + rx, cy - h / 2 + ry, cy + h / 2 - ry
    s.caminho(f"M{n(x0)},{n(yt)} V{n(yb)} A{n(rx)},{ry} 0 0 0 {n(x1)},{n(yb)} V{n(yt)}",
              fill="#fff")
    s.elipse(cx, yt, rx, ry, fill="#fff")
    s.caminho(f"M{n(x0)},{n(yt + 6)} A{n(rx)},{ry} 0 0 0 {n(x1)},{n(yt + 6)}", sw=1.1)
    s.caminho(f"M{n(x0)},{n(yt + 12)} A{n(rx)},{ry} 0 0 0 {n(x1)},{n(yt + 12)}", sw=1.1)
    s.texto(x1 + 8, cy, rotulo, ancora="start", peso="bold")
    return dict(l=x0, r=x1, t=cy - h / 2, b=cy + h / 2, x=cx, y=cy)


def objeto_dados(s, cx, cy, rotulo):
    w, h, d = 28, 36, 9
    x0, y0 = cx - w / 2, cy - h / 2
    s.caminho(f"M{n(x0)},{n(y0)} H{n(x0 + w - d)} L{n(x0 + w)},{n(y0 + d)} V{n(y0 + h)} "
              f"H{n(x0)} Z", fill="#fff")
    s.caminho(f"M{n(x0 + w - d)},{n(y0)} V{n(y0 + d)} H{n(x0 + w)}", sw=1.1)
    s.texto(cx, y0 + h + 5, rotulo, valign="top", entre=15)
    return dict(l=x0, r=x0 + w, t=y0, b=y0 + h, x=cx, y=cy)


def fig5():
    W, H = 1420, 1002
    s = Svg(W, H, "SIRCA — Processo pretendido (BPMN 2.0)")
    sq = "seta-cheia"

    def fluxo(*pts):
        s.poli(pts, seta=sq)

    def condicao(x, y, txt):
        s.texto(x, y, txt, tam=13, ancora="start")

    def assoc_dados(*pts):
        s.poli(pts, sw=1.2, dash="2 3", seta="seta-dados")

    px0, px1, py0 = 20, 1400, 58
    alturas = [("Assistente social", 160), ("Auxiliar administrativo", 215),
               ("Educador social", 150), ("Coordenação", 150),
               ("SIRCA (componente e banco)", 215)]
    py1 = py0 + sum(a for _, a in alturas)
    s.ret(px0, py0, px1 - px0, py1 - py0, fill="#fff", sw=1.6)
    s.linha(px0 + 30, py0, px0 + 30, py1, sw=1.4)
    s.texto(px0 + 15, (py0 + py1) / 2, "Instituto Semear — processo pretendido com o SIRCA",
            tam=15, peso="bold", rot=-90)
    faixas = []
    y = py0
    for nome, a in alturas:
        faixas.append((y, y + a))
        if y > py0:
            s.linha(px0 + 30, y, px1, y, sw=1.2)
        s.texto(px0 + 46, y + a / 2, nome, tam=13, peso="bold", rot=-90)
        y += a
    s.linha(px0 + 62, py0, px0 + 62, py1, sw=1.2)

    def meio(i):
        return (faixas[i][0] + faixas[i][1]) / 2

    # --- Assistente social ---------------------------------------------------
    y1 = meio(0) + 4
    sx = 125
    evento_inicio(s, sx, y1, "Família\nprocura o\nCentro")
    t1 = tarefa(s, 245, y1, 134, 72, "Registrar chegada\nna fila com\nprioridade legal\n"
                "(RF-03, RN-06)", True)
    t2 = tarefa(s, 392, y1, 112, 56, "Chamar o\npróximo da fila", False)
    t3 = tarefa(s, 527, y1, 104, 56, "Avaliar a\nfamília", False)
    g1 = 632
    gateway(s, g1, y1, "Precisa de outro\nserviço?")
    t4 = tarefa(s, 762, y1, 128, 62, "Registrar\nencaminhamento\n(PN-07)", False)
    g1m = 870
    gateway(s, g1m, y1)
    t5 = tarefa(s, 975, y1, 112, 56, "Indicar\noficina", False)
    fluxo((sx + R_EV, y1), (t1["l"], y1))
    fluxo((t1["r"], y1), (t2["l"], y1))
    fluxo((t2["r"], y1), (t3["l"], y1))
    fluxo((t3["r"], y1), (g1 - G, y1))
    fluxo((g1 + G, y1), (t4["l"], y1))
    condicao(g1 + G + 7, y1 - 8, "Sim")
    yb = y1 + 50
    fluxo((g1, y1 + G), (g1, yb), (g1m, yb), (g1m, y1 + G))
    condicao(g1 + 8, y1 + G + 16, "Não")
    fluxo((t4["r"], y1), (g1m - G, y1))
    fluxo((g1m + G, y1), (t5["l"], y1))

    # --- Auxiliar administrativo -----------------------------------------------
    y2 = meio(1) + 8
    t6 = tarefa(s, t5["x"], y2, 120, 62, "Buscar\nparticipante pelo\nnome (RF-05)", True)
    fluxo((t5["x"], t5["b"]), (t5["x"], t6["t"]))
    g2 = 1085
    gateway(s, g2, y2)
    s.texto(g2, y2 + G + 6, "Já cadastrado?", valign="top")
    t7 = tarefa(s, 1230, y2, 156, 72, "Cadastrar participante\nvinculado à família\n"
                "(RF-13, RN-02,\nRN-10)", True)
    g2m = 1352
    gateway(s, g2m, y2)
    fluxo((t6["r"], y2), (g2 - G, y2))
    fluxo((g2 + G, y2), (t7["l"], y2))
    condicao(g2 + G + 7, y2 - 8, "Não")
    yt = y2 - 62
    fluxo((g2, y2 - G), (g2, yt), (g2m, yt), (g2m, y2 - G))
    condicao(g2 + 8, yt + 16, "Sim")
    fluxo((t7["r"], y2), (g2m - G, y2))

    # mini-fluxo de implantação (grupo separado, à esquerda da raia)
    gx0, gy0, gx1, gy1 = 94, faixas[1][0] + 12, 720, faixas[1][1] - 12
    s.ret(gx0, gy0, gx1 - gx0, gy1 - gy0, rx=12, fill="none", sw=1.2, dash="9 4 2 4")
    s.texto(gx0 + 12, gy0 + 16, "Implantação (uma vez, antes do uso)", tam=13,
            ancora="start", italico=True)
    yi = faixas[1][0] + 84
    ix = 142
    evento_inicio(s, ix, yi, "Implantação")
    t15 = tarefa(s, 277, yi, 150, 62, "Rodar a carga inicial\ndos registros antigos\n(RF-12)",
                 True)
    t16 = tarefa(s, 517, yi, 156, 62, "Revisar o relatório de\nrejeições com a\n"
                 "coordenação (RNF-01)", True)
    fx_i = 655
    evento_fim(s, fx_i, yi, "Implantação\nconcluída")
    fluxo((ix + R_EV, yi), (t15["l"], yi))
    fluxo((t15["r"], yi), (t16["l"], yi))
    fluxo((t16["r"], yi), (fx_i - R_EV, yi))
    od = objeto_dados(s, (t15["r"] + t16["l"]) / 2, yi + 58, "Relatório de\nrejeições")
    assoc_dados((t15["r"] - 30, t15["b"]), (t15["r"] - 30, od["y"]), (od["l"], od["y"]))
    assoc_dados((od["r"], od["y"]), (t16["l"] + 30, od["y"]), (t16["l"] + 30, t16["b"]))

    # --- Educador social ---------------------------------------------------------
    y3 = meio(2) + 10
    t8 = tarefa(s, 300, y3, 120, 62, "Conduzir o\nencontro da\noficina", False)
    yv = faixas[2][0] + 18
    fluxo((g2m, y2 + G), (g2m, yv), (t8["x"], yv), (t8["x"], t8["t"]))
    m3 = 412
    gateway(s, m3, y3)
    t9 = tarefa(s, 520, y3, 120, 72, "Lançar a\npresença no\nmesmo dia\n(RF-01)", True)
    fluxo((t8["r"], y3), (m3 - G, y3))
    fluxo((m3 + G, y3), (t9["l"], y3))
    # anotação de texto ligada à tarefa por associação
    ax, ah = 640, 56
    s.caminho(f"M{n(ax + 12)},{n(y3 - ah / 2)} H{n(ax)} V{n(y3 + ah / 2)} H{n(ax + 12)}")
    s.texto(ax + 8, y3, "Folha de papel continua\ncomo contingência na\ntransição",
            ancora="start", entre=16)
    s.linha(t9["r"], y3, ax, y3, sw=1.2, dash="2 3")

    # --- SIRCA ---------------------------------------------------------------------
    y5 = faixas[4][0] + 68
    t10 = tarefa(s, t9["x"], y5, 132, 72, "Validar lançamento\n(RF-07, RN-01,\nRN-03, RN-04)",
                 True)
    fluxo((t9["x"], t9["b"]), (t9["x"], t10["t"]))
    g3 = 650
    gateway(s, g3, y5, "Válido?")
    fluxo((t10["r"], y5), (g3 - G, y5))
    t12 = tarefa(s, 780, y5, 136, 62, "Gravar com quem\nlançou e quando\n(RF-10)", True)
    fluxo((g3 + G, y5), (t12["l"], y5))
    condicao(g3 + G + 7, y5 - 8, "Sim")
    y5b = faixas[4][1] - 48
    t11 = tarefa(s, m3, y5b, 132, 50, "Devolver recusa\ncom o motivo", True)
    fluxo((g3, y5 + G), (g3, y5b), (t11["r"], y5b))
    condicao(g3 + 8, y5 + G + 16, "Não")
    fluxo((m3, t11["t"]), (m3, y3 + G))

    # --- Coordenação -------------------------------------------------------------
    y4 = meio(3) + 8
    tx = 880
    evento_tempo(s, tx, y4, "Fim do trimestre")
    fluxo((t12["r"], y5), (tx, y5), (tx, y4 + R_EV))
    t13 = tarefa(s, 1010, y4, 140, 72, "Emitir resumo\ntrimestral com\ncritério RN-05\n(RF-09)",
                 True)
    fluxo((tx + R_EV, y4), (t13["l"], y4))
    t14 = tarefa(s, 1180, y4, 150, 72, "Conferir e enviar ao\nmantenedor e ao\n"
                 "município (RN-08: até\no 10º dia útil)", False)
    fluxo((t13["r"], y4), (t14["l"], y4))
    fx = 1310
    evento_fim(s, fx, y4, "Prestação de\ncontas enviada")
    fluxo((t14["r"], y4), (fx - R_EV, y4))

    # repositório de dados: a gravação escreve nele e o resumo trimestral lê dele
    rep = repositorio(s, t13["x"], faixas[4][0] + 125, 64, 56, "Banco SIRCA")
    assoc_dados((t12["x"] + 30, t12["b"]), (t12["x"] + 30, rep["y"] + 4), (rep["l"], rep["y"] + 4))
    assoc_dados((t13["x"], rep["t"]), (t13["x"], t13["b"]))

    # --- legenda -------------------------------------------------------------------
    ly = py1 + 26
    s.ret(px0 + 4, ly - 11, 34, 22, rx=6, fill=AZUL_NOVA)
    s.texto(px0 + 46, ly, "Tarefa nova em relação ao processo atual", tam=13, ancora="start")
    s.ret(px0 + 340, ly - 11, 34, 22, rx=6, fill="#fff")
    s.texto(px0 + 382, ly, "Tarefa que já existe no processo atual", tam=13, ancora="start")
    return s.salvar("fig5_bpmn_pretendido.svg")


# ===========================================================================
# Figura 6 - Modelo lógico relacional (pé de galinha)
# ===========================================================================
LIN = 20  # altura da linha de coluna


def tabela(s, x, y, w, nome, cols, uq=None):
    hc = 30
    h = hc + len(cols) * LIN + 10 + (24 if uq else 0)
    s.ret(x, y, w, h, fill="#fff")
    s.ret(x, y, w, hc, fill=AZUL)
    s.texto(x + w / 2, y + hc / 2, nome, tam=15, peso="bold")
    linhas = {}
    npk = sum(1 for c in cols if "PK" in c[0])
    for i, (chave, nome_col, tipo) in enumerate(cols):
        cy = y + hc + 5 + LIN * i + LIN / 2
        linhas[nome_col] = cy
        if chave:
            s.texto(x + 7, cy, chave, tam=12, peso="bold", ancora="start")
        s.texto(x + 58, cy, nome_col, tam=13, ancora="start",
                peso="bold" if "PK" in chave else "normal")
        s.texto(x + w - 8, cy, tipo, tam=13, ancora="end", cor="#444")
    s.linha(x + 52, y + hc, x + 52, y + hc + len(cols) * LIN + 10, sw=0.8, stroke="#888")
    if npk:
        yy = y + hc + 5 + LIN * npk
        s.linha(x, yy, x + w, yy, sw=0.8, stroke="#888")
    if uq:
        yy = y + hc + len(cols) * LIN + 10
        s.linha(x, yy, x + w, yy, sw=0.8, stroke="#888")
        s.texto(x + 8, yy + 12, uq, tam=13, ancora="start")
    return dict(x=x, y=y, w=w, h=h, r=x + w, b=y + h, linhas=linhas)


def pe_galinha(s, x, y, dx, dy, tipo):
    """Símbolo de cardinalidade na ponta (x, y), com (dx, dy) apontando para fora da tabela.

    um: ||   zero_um: o|   muitos1: |<   muitos0: o<
    """
    px, py = -dy, dx

    def P(d, o=0):
        return x + dx * d + px * o, y + dy * d + py * o

    if tipo in ("muitos1", "muitos0"):
        for o in (-9, 0, 9):
            s.linha(*P(18), *P(0, o), sw=1.3)
        if tipo == "muitos1":
            s.linha(*P(24, -7), *P(24, 7), sw=1.3)
        else:
            s.circ(*P(29), 5, sw=1.3)
    elif tipo == "um":
        s.linha(*P(9, -7), *P(9, 7), sw=1.3)
        s.linha(*P(16, -7), *P(16, 7), sw=1.3)
    elif tipo == "zero_um":
        s.linha(*P(9, -7), *P(9, 7), sw=1.3)
        s.circ(*P(21), 5, sw=1.3)


def fig6():
    W, H = 1200, 860
    s = Svg(W, H, "SIRCA — Modelo lógico relacional")
    V5, V120 = "VARCHAR(5)", "VARCHAR(120)"

    fam = tabela(s, 40, 80, 310, "familia", [
        ("PK", "id_familia", V5), ("", "responsavel", V120),
        ("", "nascimento_responsavel", "DATE"), ("", "endereco", "VARCHAR(150)"),
        ("", "bairro", "VARCHAR(60)"), ("", "telefone", "VARCHAR(20)"),
        ("", "n_dependentes", "INTEGER"), ("", "renda_familiar", "NUMERIC(10,2)"),
        ("", "data_cadastro", "DATE"), ("", "situacao", "VARCHAR(10)")])
    par = tabela(s, 450, 80, 300, "participante", [
        ("PK", "id_participante", V5), ("", "nome", V120), ("FK", "id_familia", V5),
        ("", "nascimento", "DATE"), ("", "escola", "VARCHAR(80)"), ("", "turma", "VARCHAR(30)"),
        ("", "data_entrada", "DATE"), ("", "situacao", "VARCHAR(12)"),
        ("", "data_desligamento", "DATE")])
    enc = tabela(s, 850, 80, 310, "encaminhamento", [
        ("PK", "id_encaminhamento", "INTEGER"), ("", "data_encaminhamento", "DATE"),
        ("FK", "id_participante", V5), ("", "servico", "VARCHAR(60)"),
        ("", "orgao", "VARCHAR(60)"), ("", "situacao", "VARCHAR(12)"),
        ("", "retorno", "VARCHAR(15)")])
    fre = tabela(s, 450, 400, 300, "frequencia", [
        ("PK", "id_frequencia", "INTEGER"), ("FK UQ", "id_participante", V5),
        ("FK UQ", "id_oficina", "VARCHAR(10)"), ("UQ", "data_encontro", "DATE"),
        ("", "presenca", "VARCHAR(11)"), ("FK", "id_profissional", V5),
        ("", "registrado_em", "TIMESTAMP"), ("", "origem", "VARCHAR(15)")],
        uq="UQ (id_participante, id_oficina, data_encontro)")
    ofi = tabela(s, 850, 330, 310, "oficina", [
        ("PK", "id_oficina", "VARCHAR(10)"), ("", "nome", V120), ("FK", "id_profissional", V5),
        ("", "dia_semana", "VARCHAR(10)"), ("", "hora_inicio", "TIME"), ("", "hora_fim", "TIME"),
        ("", "sala", "VARCHAR(40)"), ("", "vagas", "INTEGER"), ("", "data_inicio", "DATE"),
        ("", "data_fim", "DATE")])
    pro = tabela(s, 850, 680, 310, "profissional", [
        ("PK", "id_profissional", V5), ("", "nome", V120), ("", "funcao", "VARCHAR(30)")])
    doa = tabela(s, 40, 420, 310, "doacao", [
        ("PK", "id_doacao", "INTEGER"), ("", "data_doacao", "DATE"), ("", "doador", V120),
        ("", "tipo", "VARCHAR(20)"), ("", "item", "VARCHAR(80)"),
        ("", "quantidade", "NUMERIC(10,2)"), ("", "unidade", "VARCHAR(10)"),
        ("", "destino", "VARCHAR(60)"), ("", "valor_estimado", "NUMERIC(10,2)"),
        ("", "origem_arquivo", "VARCHAR(10)")])

    # familia 1 — N participante
    y = par["linhas"]["id_familia"]
    s.linha(fam["r"], y, par["x"], y)
    pe_galinha(s, fam["r"], y, 1, 0, "um")
    pe_galinha(s, par["x"], y, -1, 0, "muitos1")

    # participante 1 — N encaminhamento
    y = enc["linhas"]["id_participante"]
    s.linha(par["r"], y, enc["x"], y)
    pe_galinha(s, par["r"], y, 1, 0, "um")
    pe_galinha(s, enc["x"], y, -1, 0, "muitos0")

    # participante 1 — N frequencia
    x = 600
    s.linha(x, par["b"], x, fre["y"])
    pe_galinha(s, x, par["b"], 0, 1, "um")
    pe_galinha(s, x, fre["y"], 0, -1, "muitos0")

    # oficina 1 — N frequencia
    y = fre["linhas"]["id_oficina"]
    s.linha(ofi["x"], y, fre["r"], y)
    pe_galinha(s, ofi["x"], y, -1, 0, "um")
    pe_galinha(s, fre["r"], y, 1, 0, "muitos0")

    # profissional 1 — N oficina
    x = 1005
    s.linha(x, pro["y"], x, ofi["b"])
    pe_galinha(s, x, pro["y"], 0, -1, "um")
    pe_galinha(s, x, ofi["b"], 0, 1, "muitos0")

    # profissional 0..1 — N frequencia
    y = fre["linhas"]["id_profissional"]
    yp = pro["y"] + 50
    xc = 800
    s.poli([(pro["x"], yp), (xc, yp), (xc, y), (fre["r"], y)])
    pe_galinha(s, pro["x"], yp, -1, 0, "zero_um")
    pe_galinha(s, fre["r"], y, 1, 0, "muitos0")

    # legenda da notação
    lx, ly = 450, 700
    s.texto(lx, ly, "Notação", tam=13, peso="bold", ancora="start")
    itens = [("um", "exatamente um"), ("zero_um", "zero ou um"),
             ("muitos1", "um ou muitos"), ("muitos0", "zero ou muitos")]
    for i, (tipo, txt) in enumerate(itens):
        yy = ly + 24 + i * 24
        s.linha(lx, yy, lx + 46, yy)
        pe_galinha(s, lx + 46, yy, -1, 0, tipo)
        s.texto(lx + 58, yy, txt, ancora="start")
    for i, (sigla, txt) in enumerate([("PK", "chave primária"), ("FK", "chave estrangeira"),
                                      ("UQ", "restrição de unicidade")]):
        s.texto(lx + 190, ly + 24 + i * 24, sigla, tam=12, peso="bold", ancora="start")
        s.texto(lx + 218, ly + 24 + i * 24, txt, ancora="start")
    return s.salvar("fig6_modelo_logico.svg")


# ===========================================================================
def gerar_png(caminho, w, h):
    png = caminho[:-4] + ".png"
    with tempfile.TemporaryDirectory() as perfil:
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--hide-scrollbars",
                        f"--user-data-dir={perfil}", f"--screenshot={png}",
                        f"--window-size={w},{h}", "file://" + caminho],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=120)
    return png


def main():
    saidas = [fig1(), fig2(), fig3(), fig5(), fig6()]
    for caminho, w, h in saidas:
        print(f"{os.path.basename(caminho)}  viewBox 0 0 {w} {h}")
        if "--png" in sys.argv:
            print("  ->", os.path.basename(gerar_png(caminho, w, h)))


if __name__ == "__main__":
    main()
