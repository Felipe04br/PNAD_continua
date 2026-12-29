# 📥 Extrator e Analisador de Microdados PNAD Contínua

Pipeline em Python que baixa os microdados trimestrais da PNAD Contínua (IBGE), filtra uma UF (padrão: Bahia) e gera estatísticas, gráficos, relatório Excel e dashboard.

> ## 🦆 Precisa de mais dados? Veja a branch [`duckdb`](../../tree/duckdb)
> Esta versão usa **pandas** e um CSV, com uma UF por vez. A branch `duckdb` faz os cálculos em SQL
> e foi feita para volumes maiores.
>
> | | Esta versão (pandas) | Branch `duckdb` |
> |---|---|---|
> | Cálculos | pandas | SQL (DuckDB) |
> | Abrangência | uma UF por vez | várias UFs ou o Brasil inteiro |
> | Armazenamento | um CSV | um Parquet por trimestre mais um banco `.duckdb` |
> | Download interrompido | recomeça tudo | aproveita os trimestres prontos |
> | Análises exclusivas | — | evolução da renda e das pessoas com renda, saúde por atividade, UFs, capital |
>
> Para trocar de versão:
>
> ```bash
> git switch duckdb
> pip install -r requirements.txt
> pip install -e ".[dev]"
> pnad extrair
> ```
>
> A branch `duckdb` não lê o CSV desta versão: é preciso extrair de novo.

## Instalação

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # versões testadas (Python 3.12+)
pip install -e ".[dev]"
```

A instalação com `-e` é necessária: o programa localiza `data/` e `apps/` a partir da pasta do projeto.

## Como executar

```bash
pnad extrair                       # 2023 a 2025, todos os trimestres
pnad extrair --anos 2025 --trimestres 1 2 --uf PE
pnad analise                       # tabelas e gráficos (pasta graficos/)
pnad relatorio                     # Relatorio_PNAD_Segmentado.xlsx
pnad dashboard
```

`--uf` aceita a sigla (`PE`) ou o código do IBGE (`26`), uma UF por vez.

O CSV fica em `data/Banco_de_dados.csv`. Se você já tem um, mova-o para lá.

Verificações: `pytest` e `ruff check .`

## Estrutura

```
apps/dashboard.py          interface Streamlit
notebooks/exploracao.ipynb uso interativo
src/pnad_continua/         extração, estatísticas, gráficos, relatório e CLI
src/pnad_continua/referencia/  tabelas CNAE em CSV
data/                      microdados (fora do Git)
tests/                     testes automatizados
```

## Consistência entre as saídas

`indicadores.py` é a fonte única das tabelas. Análise, gráficos, Excel e dashboard usam as mesmas; no dashboard elas respeitam os filtros.

No dashboard os gráficos são interativos (Plotly): passe o mouse para ver os valores, arraste para ampliar e use o ícone de câmera para salvar em PNG.

## Análises por aba

| Aba | Perguntas |
|---|---|
| Renda | Como a população se distribui por faixa? A diferença entre os sexos se mantém por hora trabalhada? |
| Escolaridade | Quanto a renda mensal e por hora varia conforme o curso? |
| Demografia | Como a renda muda com a idade? |
| Setores | Como a saúde se compara aos demais? Onde há mais mulheres? |
| Desigualdade | Quanto da renda fica com cada décimo? Há diferença entre sexos com o mesmo curso? |

Gráficos cruzados: evolução por sexo (linhas), faixas de renda por curso (barras empilhadas), pirâmide etária, setores por presença feminina e renda (bolhas), cor ou raça e sexo (mapa de calor) e curva de Lorenz com índice de Gini.

As frases de destaque são recalculadas conforme os filtros. São comparações **brutas**: não controlam outros fatores nem testam significância, portanto não indicam causa.

## Critérios de cálculo

- **Peso:** estimativas ponderadas por `V1028`. Ao juntar trimestres, o total de pessoas é a média por trimestre.
- **Renda:** rendimento **efetivo** de todos os trabalhos (`V403412`, `V403422`, `V405112`, `V405122`, `V405912`, `V405922`). Não inclui aposentadorias nem outras fontes. Média e mediana consideram apenas renda maior que zero.
- **Salário mínimo:** o do ano de cada registro.
- **Horas:** `V4039` são as habituais e `V4039C` as efetivas.
- **Escolaridade:** `V3009A` é o curso mais elevado *frequentado* (não necessariamente concluído) e não é informado para quem está estudando.

## Limitações

- Valores nominais, sem deflacionar.
- Não calcula erro amostral nem intervalos de confiança.
- Registros não são pessoas únicas: a PNAD revisita o mesmo domicílio em trimestres diferentes.
