"""Regras de negócio compartilhadas pela análise, pelo relatório e pelo dashboard."""
from pathlib import Path

import numpy as np
import pandas as pd

from pnad_continua.cnae import CNAE_MACRO

RAIZ = Path(__file__).resolve().parents[2]
CSV_PADRAO = RAIZ / "data" / "Banco_de_dados.csv"

PESO = "V1028"  # peso com calibração: quantas pessoas cada registro representa
# Rendimento EFETIVO do trabalho (dinheiro + produtos): principal, secundário e demais
COLUNAS_RENDA = ["V403412", "V403422", "V405112", "V405122", "V405912", "V405922"]
COLUNAS = ["Ano", "Trimestre", PESO, "V2007", "V2009", "V2010", "V3009A",
           "V4013", "V4039", "V4039C", *COLUNAS_RENDA]

SEXO = {1: "Homem", 2: "Mulher"}
RACA = {1: "Branca", 2: "Preta", 3: "Amarela", 4: "Parda", 5: "Indígena", 9: "Ignorado"}
INSTRUCAO = {
    1: "Creche",
    2: "Pré-escola",
    3: "Classe de alfabetização",
    4: "Alfabetização de jovens e adultos",
    5: "Antigo primário",
    6: "Antigo ginasial",
    7: "Fundamental regular",
    8: "EJA do fundamental",
    9: "Antigo científico/clássico",
    10: "Médio regular",
    11: "EJA do médio",
    12: "Superior (graduação)",
    13: "Especialização",
    14: "Mestrado",
    15: "Doutorado",
}
SEM_INSTRUCAO = "Não se aplica (inclui quem estuda)"
NAO_INFORMADO = "Não informado"

# Salário mínimo vigente na maior parte de cada ano
SALARIO_MINIMO = {2012: 622, 2013: 678, 2014: 724, 2015: 788, 2016: 880, 2017: 937,
                  2018: 954, 2019: 998, 2020: 1045, 2021: 1100, 2022: 1212,
                  2023: 1320, 2024: 1412, 2025: 1518, 2026: 1621}
FAIXAS = ["Sem rendimento do trabalho", "Até 1 SM", "1 a 2 SM", "2 a 3 SM",
          "3 a 5 SM", "5 a 10 SM", "Mais de 10 SM"]


def salario_minimo(ano: pd.Series, trimestre: pd.Series) -> pd.Series:
    sm = ano.map(SALARIO_MINIMO)
    if sm.isna().any():
        faltam = sorted(ano[sm.isna()].unique().tolist())
        raise ValueError(f"Inclua em SALARIO_MINIMO o(s) ano(s): {faltam}")
    # Em 2023 o valor era 1302 até abril
    return sm.mask((ano == 2023) & (trimestre == 1), 1302).astype(float)


def preparar(bruto: pd.DataFrame) -> pd.DataFrame:
    """Converte tipos e cria as colunas derivadas."""
    faltam = [c for c in COLUNAS if c not in bruto.columns]
    if faltam:
        raise ValueError(f"Colunas ausentes no banco de dados: {faltam}")

    df = bruto[COLUNAS].copy()
    for coluna in COLUNAS:
        if coluna != "V4013":  # código com zero à esquerda: continua texto
            df[coluna] = pd.to_numeric(df[coluna], errors="coerce")

    df["Periodo"] = df["Ano"].astype(str) + " T" + df["Trimestre"].astype(str)
    df["Sexo"] = df["V2007"].map(SEXO).fillna(NAO_INFORMADO)
    df["Raca"] = df["V2010"].map(RACA).fillna(NAO_INFORMADO)
    df["Instrucao"] = df["V3009A"].map(INSTRUCAO).fillna(SEM_INSTRUCAO)
    # Fica vazio para quem não tem atividade informada (não entra nos gráficos)
    df["Setor"] = df["V4013"].astype("string").str.zfill(5).str[:2].map(CNAE_MACRO)

    df["Renda"] = df[COLUNAS_RENDA].fillna(0).sum(axis=1)
    multiplos = df["Renda"] / salario_minimo(df["Ano"], df["Trimestre"])
    faixa = pd.cut(multiplos, [-np.inf, 0, 1, 2, 3, 5, 10, np.inf], labels=FAIXAS)
    # Faixas de renda só fazem sentido para quem tem idade de trabalhar (14+)
    df["Faixa_Renda"] = faixa.where(df["V2009"] >= 14)
    return df


def carregar(caminho=CSV_PADRAO) -> pd.DataFrame:
    caminho = Path(caminho)
    if not caminho.exists():
        raise FileNotFoundError(f"{caminho} não encontrado. Rode antes: pnad extrair")
    cabecalho = pd.read_csv(caminho, nrows=0).columns
    usar = [c for c in COLUNAS if c in cabecalho]
    return preparar(pd.read_csv(caminho, usecols=usar, dtype={"V4013": str}))


def quantil(valores: pd.Series, pesos: pd.Series, q: float) -> float:
    """Quantil ponderado: primeiro valor cujo peso acumulado alcança q do total."""
    validos = valores.notna() & pesos.notna()
    if not validos.any():
        return np.nan
    v = valores[validos].to_numpy(dtype=float)
    p = pesos[validos].to_numpy(dtype=float)
    ordem = np.argsort(v, kind="stable")
    acumulado = np.cumsum(p[ordem])
    posicao = np.searchsorted(acumulado, q * acumulado[-1])
    return float(v[ordem][min(posicao, len(v) - 1)])


def estatisticas(df: pd.DataFrame, coluna: str) -> dict:
    """Estatísticas ponderadas de uma variável numérica."""
    validos = df[coluna].notna() & df[PESO].notna()
    x, p = df.loc[validos, coluna], df.loc[validos, PESO]
    if x.empty:
        media = desvio = np.nan
    else:
        media = np.average(x, weights=p)
        desvio = np.sqrt(np.average((x - media) ** 2, weights=p))
    return {"Registros": len(x), "Média": media, "Mediana": quantil(x, p, 0.5),
            "Desvio-padrão": desvio, "Q1": quantil(x, p, 0.25), "Q3": quantil(x, p, 0.75)}


def com_renda(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["Renda"] > 0]


def renda_por_grupo(df: pd.DataFrame, grupo: str, minimo: int = 30) -> pd.DataFrame:
    """Renda média e mediana por grupo, omitindo grupos com poucos registros."""
    linhas = {}
    for nome, parte in com_renda(df).groupby(grupo, observed=True):
        if len(parte) >= minimo:
            e = estatisticas(parte, "Renda")
            linhas[nome] = {k: e[k] for k in ("Registros", "Média", "Mediana")}
    tabela = pd.DataFrame.from_dict(linhas, orient="index",
                                    columns=["Registros", "Média", "Mediana"])
    tabela.index.name = grupo
    return tabela


def populacao(df: pd.DataFrame, grupo: str) -> pd.Series:
    """Estimativa de pessoas por categoria, na média dos trimestres presentes."""
    trimestres = max(df["Periodo"].nunique(), 1)
    return df.groupby(grupo, observed=True)[PESO].sum() / trimestres
