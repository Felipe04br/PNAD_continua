# 📊 PNAD Contínua — versão DuckDB 🦆

> ## 🦆 O que muda nesta branch
> Os cálculos passaram de pandas para **SQL com DuckDB**, e o projeto ganhou escala e análises novas.
>
> | | Branch anterior | Esta branch (`duckdb`) |
> |---|---|---|
> | Cálculos | pandas | **SQL (DuckDB)** |
> | Abrangência | uma UF por vez | **várias UFs ou o Brasil inteiro** |
> | Armazenamento | um CSV | **um Parquet por trimestre** mais um banco `.duckdb` |
> | Download interrompido | recomeça tudo | **aproveita os trimestres prontos** |
> | Análises exclusivas | — | **evolução da renda e das pessoas com renda, saúde por atividade, UFs, capital** |

## Instalação

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # versões testadas (Python 3.12+)
pip install -e ".[dev]"
```

## Como executar

```bash
pnad extrair                       # Bahia, 2023 a 2025
pnad extrair --uf BA PE CE         # várias UFs (também aceita códigos: 29 26 23)
pnad extrair --uf BR               # Brasil inteiro (download e processamento bem maiores)
pnad analise                       # tabelas e gráficos
pnad relatorio                     # Excel
pnad dashboard
```

### Escolher anos, trimestres e estados

Sem opções, `pnad extrair` baixa **2023 a 2025**, os quatro trimestres, da **Bahia**.

| Opção | O que define | Padrão | Exemplo |
|---|---|---|---|
| `--anos` | um ou mais anos | `2023 2024 2025` | `--anos 2022 2023` |
| `--trimestres` | um ou mais trimestres (1 a 4) | `1 2 3 4` | `--trimestres 1 2` |
| `--uf` | siglas ou códigos das UFs, ou `BR` para o país inteiro | `BA` (29) | `--uf BA PE` |
| `--refazer` | baixa de novo o que já existe | desligado | `--refazer` |

```bash
pnad extrair --anos 2024                          # um ano
pnad extrair --anos 2022 2023 2024                # vários anos (separados por espaço)
pnad extrair --anos 2024 --trimestres 1 2         # só o 1º e o 2º trimestres
pnad extrair --anos 2023 2024 --uf BA SP          # BA e SP
```

- **O banco contém só o que foi pedido no último comando.** Se ele tem 2023 e você roda `--anos 2024`,
  o novo banco terá apenas 2024. Para manter os dois, use `--anos 2023 2024`.
- Os trimestres já baixados com as mesmas UFs são aproveitados.
- Os trimestres valem para **todos** os anos informados. Se o ano em curso ainda não tem os quatro
  publicados, a extração falha e o banco não é gerado: limite com `--trimestres`.
- Há salário mínimo cadastrado de 2012 a 2026. A renda é nominal: comparar anos inclui a inflação.

### Regra de funcionamento

Análise, relatório, dashboard e notebook **só funcionam com o `data/pnad.duckdb` pronto**:

- o banco só é gerado quando **todos os trimestres pedidos** são extraídos;
- se algum falhar, rode de novo: os prontos são aproveitados;
- um banco já existente continua valendo se uma nova extração falhar;
- se o banco já existe, não é preciso internet nem os arquivos Parquet.

O CSV das versões anteriores não é mais aceito. Todos os trimestres precisam ter as mesmas UFs.
Antes de extrair de novo, feche o dashboard (no Windows, um arquivo aberto não pode ser substituído).

## Arquitetura

```
FTP do IBGE → Parquet → (extração completa) → data/pnad.duckdb → indicadores.py → gráficos, Excel, dashboard
```

| Arquivo | Conteúdo |
|---|---|
| `banco.py` | criação e leitura do banco, filtros e estatísticas em SQL |
| `indicadores.py` | fonte única das tabelas |
| `extracao.py` | download e recorte das colunas em SQL |
| `rotulos.py`, `cnae.py`, `layout.py` | referências e posições das variáveis |

Consulta direta, em um notebook:

```python
from pnad_continua import banco
con = banco.abrir()
con.sql("SELECT UF, COUNT(*) FROM base GROUP BY UF").df()
```

## Dashboard

Gráficos interativos (Plotly) e frases de destaque recalculadas conforme os filtros. Abas: Renda, Escolaridade, Demografia, Setores, Desigualdade, Evolução, Saúde e Território, com linhas, barras empilhadas, pirâmide etária, bolhas, mapa de calor e curva de Lorenz. As comparações são brutas e não indicam causa.

**Vindo da versão anterior desta branch?** O banco ganhou colunas: rode `pnad extrair` de novo (os Parquet já baixados são aproveitados).

## Critérios e limitações

- Estimativas ponderadas por `V1028`; ao juntar trimestres, o total de pessoas é a média por trimestre.
- Renda = rendimento efetivo de todos os trabalhos, **nominal** (a evolução no tempo inclui a inflação).
- Comparações de renda omitem grupos com menos de 30 registros.
- Saúde = CNAE 86 (atenção à saúde humana) e 48071, que reúne comércio de produtos farmacêuticos, médicos e cosméticos, não só farmácias.
- `V3009A` é o curso mais elevado frequentado e não é informado para quem está estudando.
- Não calcula erro amostral.

Testes: `pytest` e `ruff check .`
