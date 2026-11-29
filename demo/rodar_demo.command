#!/bin/bash
# SIRCA - demonstracao da banca. No Mac: dois cliques neste arquivo.
# (se o Mac bloquear na primeira vez: botao direito > Abrir > Abrir)
cd "$(dirname "$0")/.." || exit 1
printf '\033]0;SIRCA - Demonstracao da banca\007'
printf '\033[8;42;132t'   # janela maior, para o telao
PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
if [ ! -d demo/motor/node_modules ] && command -v npm >/dev/null 2>&1; then
  echo "Primeira vez neste computador: instalando o PostgreSQL embutido (npm install)..."
  (cd demo/motor && npm install --silent --no-audit --no-fund)
fi
"$PY" demo/demo_banca.py "$@"
echo
read -n 1 -r -s -p "Pressione qualquer tecla para fechar esta janela..."
echo
