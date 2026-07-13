# Trindade Analytics Pipeline

Pipeline automatizado de **análise estatística de desempenho** para sistemas de previsão: recebe um log de operações em CSV e gera, em segundos, um **relatório PDF executivo** e um **dashboard Excel com fórmulas vivas** — com as métricas que separam sorte de habilidade.

> Projeto derivado do Sistema Trindade, um pipeline multi-agente de análise preditiva esportiva operado em Shadow Mode (validação em papel, sem capital real). Os dados de exemplo deste repositório são **simulados** — gerados para validar o pipeline de ponta a ponta, o que é declarado nos próprios artefatos de saída.

## O que ele faz

```
resultados_log.csv ──► métricas.py ──► gerar_relatorio.py ──► relatorio_desempenho.pdf
                            │
                            └────────► gerar_planilha.py ──► painel_desempenho.xlsx
```

**Relatório PDF** (ReportLab + matplotlib): KPIs em cartões, curva patrimonial com painel de drawdown, dispersão de calibração do modelo, distribuição de CLV e amostra do log com destaque por resultado.

**Dashboard Excel** (openpyxl): aba *Painel* com blocos de KPI e gráficos embutidos, aba *Log* com 200 registros formatados (filtros, formatação condicional, colunas de pico/drawdown calculadas por fórmula) e aba *Calibração*. **Nenhum valor é hardcoded** — todas as métricas são fórmulas sobre a aba Log: altere o log e o painel recalcula.

## Métricas implementadas — e por quê

| Métrica | O que mede | Por que importa |
|---|---|---|
| **CLV** (Closing Line Value) | Se o preço obtido bateu a linha de fechamento | Melhor indicador de edge real; lucro com CLV negativo tende a ser sorte |
| **Calibração** | Se "o modelo diz 60%" acontece ~60% das vezes | Detecta excesso de confiança (artefato 0%/100% de amostra fina) |
| **ROI / yield** | Lucro ÷ total apostado | Só significativo com amostra grande |
| **Taxa de acerto** | % de acertos | Lida sempre junto do break-even implícito (1/odd média) — isolada, não prova nada |
| **Drawdown máximo** | Pior queda em relação ao pico | A métrica de risco que curvas de lucro escondem |

## Como rodar

```bash
pip install -r requirements.txt

# Relatório PDF
python src/gerar_relatorio.py data/resultados_log_exemplo.csv --banca-inicial 1000 --saida saida/

# Dashboard Excel
python src/gerar_planilha.py data/resultados_log_exemplo.csv --banca-inicial 1000 --saida saida/
```

Saídas de exemplo prontas em [`docs/exemplos/`](docs/exemplos/).

## Formato do log de entrada

CSV com as colunas obrigatórias:

```
jogo_id, dia, jogo, mercado, prob_modelo, odd, odd_fechamento, stake, resultado
```

`clv`, `lucro_prejuizo` e `banca_resultante` são derivadas automaticamente quando ausentes. Logs malformados falham cedo, com mensagem clara (`ValueError` listando as colunas faltantes).

## Arquitetura

- `src/metricas.py` — núcleo estatístico puro (pandas/numpy), sem I/O de apresentação; retorna um `dataclass` imutável. Testável isoladamente.
- `src/graficos.py` — camada de visualização (matplotlib headless), paleta e estilo centralizados.
- `src/gerar_relatorio.py` — composição do PDF (ReportLab Platypus) via CLI.
- `src/gerar_planilha.py` — composição do Excel (openpyxl) via CLI; métricas como fórmulas, não valores.

Separação deliberada: **cálculo, visualização e apresentação não se misturam**, então trocar o CSV de domínio (outro tipo de log de previsões) exige mudar apenas o mapeamento de colunas.

## Stack

Python 3.10+ · pandas · numpy · matplotlib · ReportLab · openpyxl

## Integridade estatística

O pipeline foi desenhado para **honestidade com os números**: taxa de acerto nunca aparece sem o break-even ao lado, o drawdown é exibido com o mesmo destaque do lucro, e a origem dos dados (real ou simulada) é declarada no subtítulo de cada artefato via `--origem-dados`. Um relatório que esconde o risco não é um relatório — é marketing.
