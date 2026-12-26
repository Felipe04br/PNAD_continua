"""Fonte única das tabelas usadas nos gráficos, na análise, no Excel e no dashboard."""
from dataclasses import dataclass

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
        return Indicador(chave, titulo, renda, tabela, "Mediana", **opcoes)

    def pessoas(chave, titulo, base, dados, grupo, ordem=None, **opcoes):
        return Indicador(chave, titulo, base, _pessoas(dados, grupo, ordem), "Pessoas", **opcoes)

    lista = [
        pessoas("faixas_rendimento", "População por faixa de renda", todos_14, df,
                "Faixa_Renda", pnad.FAIXAS),
        mediana("mediana_sexo", "Renda mediana por sexo", "Sexo"),
        mediana("mediana_raca", "Renda mediana por cor ou raça", "Raca", raca, horizontal=True),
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
    return [i for i in lista if not i.tabela.empty]
