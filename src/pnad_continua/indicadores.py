"""Fonte única das tabelas usadas nos gráficos, na análise, no Excel e no dashboard."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pnad_continua import estatisticas as pnad


@dataclass(frozen=True)
class Indicador:
    chave: str  # nome do PNG e da aba do Excel (máximo de 31 caracteres)
    titulo: str
    base: str  # quem entra na conta
    tabela: pd.DataFrame
    coluna: str  # coluna da tabela que vai para o gráfico
    horizontal: bool = False
    maiores: int | None = None  # o gráfico mostra só os N maiores; a tabela mostra todos
    unidade: str = "pessoas"  # "reais", "pessoas" ou "percentual"
    # "barra", "linha", "empilhada", "piramide", "dispersao", "calor" ou "lorenz"
    tipo: str = "barra"

    @property
    def eixo(self) -> str:
        return {"reais": "R$", "pessoas": "Pessoas (estimativa)", "percentual": "%"}[self.unidade]

    @property
    def serie(self) -> pd.Series:
        serie = self.tabela[self.coluna]
        return serie if self.maiores is None else serie.sort_values().tail(self.maiores)


def resumo(df):
    """Estatísticas das variáveis numéricas (as mesmas em todas as saídas)."""
    linhas = {
        "Idade": pnad.estatisticas(df, "V2009"),
        "Horas habituais": pnad.estatisticas(df, "V4039"),
        "Horas efetivas": pnad.estatisticas(df, "V4039C"),
        "Renda do trabalho (> 0)": pnad.estatisticas(pnad.com_renda(df), "Renda"),
    }
    return pd.DataFrame.from_dict(linhas, orient="index").rename_axis("Variável")


def _ordenar(tabela, ordem):
    if ordem is None:
        return tabela
    return tabela.reindex([i for i in ordem if i in tabela.index]).rename_axis(tabela.index.name)


def _pessoas(df, grupo, ordem=None):
    pessoas = pnad.populacao(df, grupo)
    percentual = 100 * pessoas / pessoas.sum()
    tabela = pd.DataFrame({"Pessoas": pessoas, "Percentual": percentual})
    tabela.index = tabela.index.astype(object)
    return _ordenar(tabela.rename_axis(grupo), ordem)


def calcular(df):
    """Todos os indicadores com dados, na ordem de apresentação."""
    instrucao = [*pnad.INSTRUCAO.values(), pnad.SEM_INSTRUCAO]
    raca = [*pnad.RACA.values(), pnad.NAO_INFORMADO]
    idades = df.dropna(subset=["V2009"])
    horas = df.dropna(subset=["V4039"])
    idades = idades.assign(Idade=(idades["V2009"] // 5 * 5).astype(int))
    horas = horas.assign(Horas=(horas["V4039"] // 10 * 10).astype(int))

    todos_14 = "População de 14 anos ou mais"
    geral = "Todas as idades"
    renda = "Quem tem renda do trabalho; grupos com 30 ou mais registros"

    def mediana(chave, titulo, grupo, ordem=None, **opcoes):
        tabela = _ordenar(pnad.renda_por_grupo(df, grupo), ordem)
        return Indicador(chave, titulo, renda, tabela, "Mediana", unidade="reais", **opcoes)

    def pessoas(chave, titulo, base, dados, grupo, ordem=None, **opcoes):
        return Indicador(chave, titulo, base, _pessoas(dados, grupo, ordem), "Pessoas", **opcoes)

    lista = [
        pessoas("faixas_rendimento", "População por faixa de renda", todos_14, df,
                "Faixa_Renda", pnad.FAIXAS),
        mediana("mediana_sexo", "Renda mediana por sexo", "Sexo"),
        Indicador("media_raca", "Renda média por cor ou raça", renda,
                  _ordenar(pnad.renda_por_grupo(df, "Raca"), raca), "Média", horizontal=True,
                  unidade="reais"),
        mediana("mediana_instrucao", "Renda mediana por curso mais elevado", "Instrucao", instrucao),
        mediana("setores_renda", "Setores com maior renda mediana", "Setor", horizontal=True, maiores=10),
        pessoas("idade", "Distribuição de idade (classes de 5 anos)", geral, idades, "Idade"),
        pessoas("populacao_raca", "População por cor ou raça", geral, df, "Raca", raca),
        pessoas("populacao_instrucao", "Curso mais elevado frequentado", geral, df, "Instrucao", instrucao),
        pessoas("setores_ocupacao", "Setores com mais pessoas", "Quem informou atividade", df, "Setor",
                horizontal=True, maiores=20),
        pessoas("horas_habituais", "Horas habituais por semana (classes de 10 h)",
                "Quem informou horas", horas, "Horas"),
    ]
    lista += _aprofundadas(df) + _visuais(df)
    return [i for i in lista if not i.tabela.empty]


def decimos_de_renda(df):
    """Fatia da soma das rendas que fica com cada décimo da população com renda (ponderado)."""
    dados = pnad.com_renda(df).dropna(subset=[pnad.PESO]).sort_values(["Renda", pnad.PESO])
    if len(dados) < 30:
        return pd.DataFrame(columns=["Percentual"])
    peso = dados[pnad.PESO]
    posicao = (peso.cumsum() - peso / 2) / peso.sum()  # ponto médio de cada registro
    decimo = (posicao * 10).astype(int).clip(0, 9) + 1
    massa = (dados["Renda"] * peso).groupby(decimo).sum()
    tabela = pd.DataFrame({"Percentual": 100 * massa / massa.sum()})
    tabela.index = [f"{d}º" for d in tabela.index]
    return tabela.rename_axis("Décimo")


def _razao_mulher_homem(df, grupo, minimo=30):
    """Renda mediana das mulheres como % da dos homens, dentro de cada categoria."""
    linhas = {}
    for nome, parte in pnad.com_renda(df).groupby(grupo):
        homens, mulheres = parte[parte["Sexo"] == "Homem"], parte[parte["Sexo"] == "Mulher"]
        if len(homens) >= minimo and len(mulheres) >= minimo:
            h = pnad.estatisticas(homens, "Renda")["Mediana"]
            m = pnad.estatisticas(mulheres, "Renda")["Mediana"]
            linhas[nome] = {"Homem": h, "Mulher": m, "Percentual": 100 * m / h}
    tabela = pd.DataFrame.from_dict(linhas, orient="index",
                                    columns=["Homem", "Mulher", "Percentual"])
    return tabela.rename_axis(grupo)


def _percentual_mulheres(df, grupo, minimo=30):
    linhas = {}
    for nome, parte in df.dropna(subset=[grupo, pnad.PESO]).groupby(grupo):
        if len(parte) >= minimo:
            mulheres = parte.loc[parte["Sexo"] == "Mulher", pnad.PESO].sum()
            linhas[nome] = {"Registros": len(parte),
                            "Percentual": 100 * mulheres / parte[pnad.PESO].sum()}
    tabela = pd.DataFrame.from_dict(linhas, orient="index", columns=["Registros", "Percentual"])
    return tabela.sort_values("Percentual").rename_axis(grupo)


def _aprofundadas(df):
    """Cruzamentos que alimentam as cinco abas do dashboard."""
    instrucao = [*pnad.INSTRUCAO.values(), pnad.SEM_INSTRUCAO]
    renda = "Quem tem renda do trabalho; grupos com 30 ou mais registros"

    # Renda por hora: trabalho principal dividido pelas horas efetivas nele
    principal = df["V403412"].fillna(0) + df["V403422"].fillna(0)
    valido = (principal > 0) & (df["V4039C"] > 0)
    hora = df[valido].assign(Renda=principal[valido] / (df.loc[valido, "V4039C"] * 30 / 7))
    base_hora = "Trabalho principal, com horas efetivas na semana; grupos com 30 ou mais registros"

    idade = df[df["V2009"] >= 14]
    inicio = (idade["V2009"] // 10 * 10).astype(int)
    idade = idade.assign(Faixa_Etaria=inicio.astype(str) + " a " + (inicio + 9).astype(str))
    idade.loc[inicio == 10, "Faixa_Etaria"] = "14 a 19"
    idade.loc[inicio >= 60, "Faixa_Etaria"] = "60 ou mais"

    saude = df.assign(Saude=None)
    codigo = df["V4013"].astype("string").str.zfill(5).str[:2]
    saude.loc[codigo.notna(), "Saude"] = "Demais setores"
    saude.loc[(codigo == "86").fillna(False), "Saude"] = "Saúde humana"

    def reais(chave, titulo, base, dados, grupo, ordem=None, **opcoes):
        tabela = _ordenar(pnad.renda_por_grupo(dados, grupo), ordem)
        return Indicador(chave, titulo, base, tabela, "Mediana", unidade="reais", **opcoes)

    def percentual(chave, titulo, base, tabela, **opcoes):
        return Indicador(chave, titulo, base, tabela, "Percentual", unidade="percentual", **opcoes)

    return [
        reais("hora_sexo", "Renda mediana por hora, por sexo", base_hora, hora, "Sexo"),
        reais("hora_instrucao", "Renda mediana por hora, por curso", base_hora, hora,
              "Instrucao", instrucao),
        reais("renda_idade", "Renda mediana por faixa etária", renda, idade, "Faixa_Etaria"),
        reais("saude_comparacao", "Saúde e demais setores: renda mediana", renda, saude, "Saude"),
        percentual("mulheres_setor", "Participação das mulheres em cada setor",
                   "Quem informou atividade; setores com 30 ou mais registros",
                   _percentual_mulheres(df, "Setor"), horizontal=True),
        percentual("razao_sexo_instrucao", "Renda das mulheres em % da dos homens, por curso",
                   "Medianas; 100% = igualdade; 30 ou mais registros de cada sexo",
                   _ordenar(_razao_mulher_homem(df, "Instrucao"), instrucao)),
        percentual("decimos_renda", "Fatia da renda total em cada décimo",
                   "Quem tem renda do trabalho, do 1º (menor) ao 10º (maior)", decimos_de_renda(df)),
    ]


def lorenz(df):
    """Curva de Lorenz (a cada 5% da população) e índice de Gini da renda do trabalho."""
    dados = pnad.com_renda(df).dropna(subset=[pnad.PESO]).sort_values("Renda", kind="stable")
    if len(dados) < 30:
        return pd.DataFrame(columns=["Renda acumulada"]), float("nan")
    peso = dados[pnad.PESO]
    pop = np.concatenate([[0], peso.cumsum() / peso.sum()])
    massa = (dados["Renda"] * peso).cumsum()
    renda = np.concatenate([[0], massa / massa.iloc[-1]])
    gini = 1 - float(np.sum(np.diff(pop) * (renda[1:] + renda[:-1])))
    pontos = np.arange(0, 101, 5)
    tabela = pd.DataFrame({"Renda acumulada": 100 * np.interp(pontos / 100, pop, renda)},
                          index=pd.Index(pontos, name="% da população"))
    return tabela, gini


def _medianas_cruzadas(df, linhas, minimo=30):
    """Renda mediana por (categoria, sexo); células com poucos registros ficam vazias."""
    celulas = {}
    for (linha, sexo), parte in pnad.com_renda(df).groupby([linhas, "Sexo"]):
        if len(parte) >= minimo:
            celulas.setdefault(linha, {})[sexo] = pnad.estatisticas(parte, "Renda")["Mediana"]
    tabela = pd.DataFrame.from_dict(celulas, orient="index").sort_index()
    return tabela[sorted(tabela.columns)].rename_axis(linhas)


def _faixas_por_curso(df, minimo=30):
    """Dentro de cada curso, o percentual de pessoas (14+) em cada faixa de renda."""
    linhas = {}
    for curso, parte in df.dropna(subset=["Faixa_Renda", pnad.PESO]).groupby("Instrucao"):
        if len(parte) >= minimo:
            pesos = parte.groupby("Faixa_Renda", observed=False)[pnad.PESO].sum()
            linhas[curso] = (100 * pesos / pesos.sum()).to_dict()
    tabela = pd.DataFrame.from_dict(linhas, orient="index", columns=pnad.FAIXAS)
    ordem = [*pnad.INSTRUCAO.values(), pnad.SEM_INSTRUCAO]
    return _ordenar(tabela.rename_axis("Instrucao"), ordem)


def _piramide(df):
    dados = df.dropna(subset=["V2009", pnad.PESO])
    dados = dados[dados["Sexo"].isin(["Homem", "Mulher"])]
    if dados.empty:
        return pd.DataFrame()
    inicio = (dados["V2009"] // 5 * 5).clip(upper=80).astype(int)
    trimestres = df["Periodo"].nunique()
    tabela = dados.groupby([inicio, "Sexo"])[pnad.PESO].sum().unstack(fill_value=0) / trimestres
    tabela.index = [f"{i} a {i + 4}" if i < 80 else "80 ou mais" for i in tabela.index]
    tabela.columns.name = None
    return tabela.rename_axis("Idade")


def _setores_cruzados(df, minimo=30):
    mulheres = _percentual_mulheres(df, "Setor", minimo)["Percentual"]
    renda = pnad.renda_por_grupo(df, "Setor", minimo)["Mediana"]
    pessoas = pnad.populacao(df, "Setor")
    tabela = pd.concat({"Mulheres (%)": mulheres, "Mediana": renda, "Pessoas": pessoas},
                       axis=1, join="inner")
    return tabela.rename_axis("Setor")


def _visuais(df):
    """Gráficos que cruzam mais de uma variável."""
    renda = "Quem tem renda do trabalho; células com 30 ou mais registros"

    evolucao = _medianas_cruzadas(df, "Periodo")
    if len(evolucao) < 2:  # uma linha precisa de pelo menos dois períodos
        evolucao = evolucao.iloc[0:0]
    faixas = _faixas_por_curso(df)
    piramide = _piramide(df)
    setores = _setores_cruzados(df)
    raca = _medianas_cruzadas(df, "Raca")
    curva, gini = lorenz(df)

    def primeira(tabela, padrao):
        return tabela.columns[0] if len(tabela.columns) else padrao

    return [
        Indicador("evolucao_sexo", "Evolução da renda mediana por sexo",
                  renda + "; valores nominais", evolucao, primeira(evolucao, "Homem"),
                  unidade="reais", tipo="linha"),
        Indicador("faixas_por_curso", "Faixas de renda dentro de cada curso",
                  "População de 14 anos ou mais; cursos com 30 ou mais registros", faixas,
                  pnad.FAIXAS[0], unidade="percentual", tipo="empilhada"),
        Indicador("piramide_etaria", "Pirâmide etária", "Todas as idades; média por trimestre",
                  piramide, primeira(piramide, "Homem"), tipo="piramide"),
        Indicador("setores_dispersao", "Setores: presença feminina e renda",
                  "Setores com 30 ou mais registros; o tamanho do círculo indica pessoas",
                  setores, "Mediana", unidade="reais", tipo="dispersao"),
        Indicador("calor_raca_sexo", "Renda mediana por cor ou raça e sexo", renda, raca,
                  primeira(raca, "Homem"), unidade="reais", tipo="calor"),
        Indicador("lorenz", "Curva de Lorenz",
                  f"Quem tem renda do trabalho; índice de Gini = {gini:.3f}".replace(".", ","),
                  curva, "Renda acumulada", unidade="percentual", tipo="lorenz"),
    ]
