# Componente M108 — SIRCA

## Conteúdo
- `src/sessao.py`: registro de presença e histórico desfazer/refazer com duas pilhas.
- `src/fila_atendimento.py`: duas filas (prioritária e comum), com classificador configurável.
- `src/indice.py`: índice de participantes por código com dicionário.
- `src/busca.py`: ordenação e busca binária por nome.
- `src/consultas.py`: resumo trimestral e execução de consultas parametrizadas.
- `testes/`: testes automatizados com pytest.
- `medicao/`: comparação de busca sequencial, índice por dicionário e busca binária.

## Execução (na raiz do repositório)
```bash
python -m pip install pytest
python -m pytest -q componente/testes
python componente/src/main.py
python componente/medicao/executar_medicao.py
```

## Observações de integração
1. A classificação da fila foi deixada configurável. Conecte o classificador à regra RN-06 literal do documento oficial antes da banca.
2. A função `resumo_trimestral` agrupa por trimestre-calendário e situação. Confira a regra RN-05 e os nomes/campos do banco com o SQL do grupo antes de integrar.
3. Os testes usam dados sintéticos inventados exclusivamente para teste; nenhum arquivo de base do Instituto Semear deve ser adicionado ao repositório.
4. A medição é experimental, depende do computador/ambiente e não deve ser apresentada como resultado universal.
