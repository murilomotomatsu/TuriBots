# INSS Predictor - Relatório de Análise

**Gerado em:** 2026-01-21 23:20:33
**Schema Version:** v1

## 1. Resumo da Pipeline

| Métrica | Valor |
|---------|-------|
| Total de casos | 120 |
| Casos OK | 120 |
| Casos retry_pro | 0 |
| Casos failed | 0 |
| Taxa de sucesso | 100.0% |

## 2. Baseline Determinístico

| Métrica | Valor |
|---------|-------|
| mae | R$ 177,880.44 |
| n_cases | 78 |

## 3. Modelo ML (GradientBoosting)

| Métrica | Valor |
|---------|-------|
| MAE (R$) | R$ 32,378.08 |
| MAPE (%) | 215.6% |
| % dentro de ±5% | 73.0% |
| % dentro de ±10% | 83.8% |
| Amostras de treino | 37 |

## 4. Importância das Features

| Feature | Importância |
|---------|-------------|
| max_remuneracao | 0.3838 |
| num_fontes_pagadoras | 0.2489 |
| qtd_competencias_acima_teto | 0.1548 |
| total_remuneracao | 0.1363 |
| mean_remuneracao | 0.0526 |
| num_competencias_cnis | 0.0237 |
| has_fpas_639 | 0.0000 |
| has_empregado | 0.0000 |
| prop_rem_empregado | 0.0000 |
| prop_rem_ci_11 | 0.0000 |

## 5. Segmentação por Erro

| Segmento | Quantidade | % |
|----------|------------|---|
| low_error | 27 | 73.0% |
| medium_error | 4 | 10.8% |
| high_error | 2 | 5.4% |
| very_high_error | 4 | 10.8% |

## 6. Top 10 Maiores Erros

| Case ID | Real | Predito | Erro (R$) | Erro (%) |
|---------|------|---------|-----------|----------|
| ANDRE_VICENTE_DE_LAZARI | R$ 238,787.42 | R$ 238,481.72 | R$ 305.70 | 0.1% |
| VINICIUS_MEDINA_DE_FARIAS | R$ 27,966.66 | R$ 27,670.93 | R$ 295.73 | 1.1% |
| DANIELA_GOMES_DE_ALMEIDA | R$ 88,828.80 | R$ 88,590.63 | R$ 238.17 | 0.3% |
| DEBORAH_MESSIAS_BEZERRA | R$ 3.00 | R$ 213.95 | R$ 210.95 | 7031.8% |
| JANAINA_SANTOS_DA_MOTA_CPF | R$ 3,750.19 | R$ 3,942.11 | R$ 191.92 | 5.1% |
| RICARDO_DA_SILVEIRA | R$ 7,179.84 | R$ 7,000.61 | R$ 179.23 | 2.5% |
| LUCIANE_CRISTINA_DE_ALMEIDA_NO | R$ 6,171.61 | R$ 6,001.06 | R$ 170.55 | 2.8% |
| JULIANO_FARIA_COSTA | R$ 39,911.76 | R$ 39,744.55 | R$ 167.21 | 0.4% |
| EVELIN_PIRES_CARDOSO_ROCHA | R$ 7,292.69 | R$ 7,442.67 | R$ 149.98 | 2.1% |
| CLEITON_JOSE_DE_OLIVEIRA | R$ 4,639.43 | R$ 4,500.75 | R$ 138.68 | 3.0% |

## 7. Recomendações

### Regras/Heurísticas
- Casos com FPAS 639 têm comportamento específico (contribuição dupla)
- Contribuinte Individual 11% vs 20% afeta cálculo significativamente
- Competências acima do teto são principais drivers de restituição

### Próximos Passos
1. Revisar casos com erro > 20% manualmente
2. Adicionar mais features se houver novos padrões
3. Considerar ensemble com baseline + ML
4. Expandir dataset com mais casos
