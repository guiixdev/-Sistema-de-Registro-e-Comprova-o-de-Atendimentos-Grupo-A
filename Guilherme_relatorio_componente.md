# Relatório individual — Componente e estudo de desempenho (M108)

**Integrante:** Guilherme Henrique Ferreira da Cruz  
**Projeto:** SIRCA — Sistema de Registro e Comprovação de Atendimentos  
**Ciclo:** 3

## 1. Escopo da contribuição
Esta contribuição implementa estruturas de organização e recuperação de informações: histórico com duas pilhas, duas filas de atendimento, índice por código com dicionário e busca binária por nome. Inclui testes automatizados e um roteiro de medição com dados sintéticos.

## 2. Estruturas utilizadas
- **Duas pilhas (desfazer/refazer):** a pilha de desfazer registra a ação inversa da última operação; ao desfazer, a ação é transferida para a pilha de refazer. Uma nova operação limpa o histórico de refazer.
- **Duas filas:** atendimentos prioritários e comuns são mantidos separadamente. O atendimento prioritário é retirado primeiro; dentro de cada fila, vale FIFO. O classificador foi parametrizado para receber a regra oficial RN-06.
- **Índice por código:** um dicionário associa código do participante ao respectivo objeto. A consulta média é O(1), sujeita ao comportamento de hash e a colisões.
- **Busca binária por nome:** exige a coleção ordenada pela mesma chave usada na busca; reduz o intervalo pela metade a cada comparação, com O(log n) por busca após a ordenação.

## 3. Testes
Os testes cobrem operações válidas e casos-limite: histórico vazio, situação inválida, prioridade, fila vazia, código duplicado, atualização/remoção, nome inexistente e nomes repetidos. Execução: `python -m pytest -q componente/testes`.

## 4. Medição de desempenho
O script `componente/medicao/executar_medicao.py` cria conjuntos sintéticos de 100, 1.000, 5.000 e 10.000 registros e mede o tempo médio de:
1. busca sequencial por código;
2. consulta por dicionário;
3. busca binária por nome em lista previamente ordenada.

O script gera `resultados_medicao.csv` no próprio diretório. Os tempos variam conforme hardware, versão do Python e carga do sistema. A medição compara operações em memória e não representa o tempo total de uma consulta ao banco de dados.

## 5. Estudo econômico — método e limites
A automação pode reduzir o tempo gasto em localização de registros e conferência manual. Para evitar inventar valores, o benefício financeiro deve ser calculado com dados reais de operação fornecidos e validados pela equipe/Instituto.

Definições:
- `N`: número de buscas realizadas no período;
- `t_manual`: tempo médio de uma busca manual, em minutos;
- `t_sistema`: tempo médio de uma busca no sistema, em minutos;
- `C_hora`: custo estimado da hora de trabalho, em R$/hora;
- `C_implantacao`: custo de implantação, treinamento e infraestrutura no período, em R$.

Fórmulas:
- Horas economizadas = `N × (t_manual − t_sistema) ÷ 60`
- Economia bruta = `Horas economizadas × C_hora`
- Benefício líquido = `Economia bruta − C_implantacao`
- ROI (%) = `(Benefício líquido ÷ C_implantacao) × 100`, quando `C_implantacao > 0`

Não se atribuem valores fictícios a `N`, tempos ou custos. Preencha a planilha oficial do estudo econômico com os dados e premissas aprovados pela equipe. Este relatório não substitui a planilha E3.5 oficial.

## 6. Limitações e validações pendentes
- Confirmar a regra de prioridade RN-06 no documento de requisitos e ajustar o classificador, se necessário.
- Confirmar a regra de cálculo do resumo trimestral RN-05 antes de integrar com a consulta SQL oficial.
- Confirmar o contrato de dados e a assinatura das funções com o restante do código da equipe.
- Executar os testes e a medição no ambiente final da equipe e anexar os resultados reais obtidos.

## 7. Reprodutibilidade e proteção dos dados
Os testes e a medição usam apenas dados sintéticos. Não incluir planilhas, CSVs, dumps ou arquivos da base do Instituto no repositório público.
