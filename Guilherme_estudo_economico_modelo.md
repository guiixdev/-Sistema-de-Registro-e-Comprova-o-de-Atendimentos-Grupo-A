# Estudo econômico — modelo de cálculo (componente M108)

Este documento registra o método de cálculo, sem inventar dados operacionais ou custos. Os valores devem ser preenchidos a partir da planilha oficial E3.5 e de premissas aprovadas pela equipe.

| Variável | Descrição | Unidade |
|---|---|---|
| N | Quantidade de buscas no período | buscas |
| t_manual | Tempo médio por busca manual | minutos |
| t_sistema | Tempo médio por busca no sistema | minutos |
| C_hora | Custo da hora de trabalho | R$/hora |
| C_implantacao | Implantação, treinamento e infraestrutura no período | R$ |

**Cálculos**
1. Horas economizadas = `N × (t_manual − t_sistema) / 60`
2. Economia bruta = `Horas economizadas × C_hora`
3. Benefício líquido = `Economia bruta − C_implantacao`
4. ROI (%) = `(Benefício líquido / C_implantacao) × 100`, se o custo de implantação for maior que zero.

**Cuidados:** usar períodos equivalentes; não contar duas vezes o mesmo benefício; separar custos iniciais e recorrentes; registrar a fonte de cada premissa; não tratar tempos de benchmark sintético como tempos reais de atendimento.
