"""Gráficos usados tanto pelo script de análise quanto pelo dashboard."""
import matplotlib.pyplot as plt

from pnad_continua import estatisticas as pnad

COR = "#20B2AA"


def barras(serie, titulo, eixo, horizontal=False):
    fig, ax = plt.subplots(figsize=(10, 6))
    serie.plot(kind="barh" if horizontal else "bar", color=COR, edgecolor="black", ax=ax)
    ax.set_title(titulo)
    ax.set_xlabel(eixo if horizontal else "")
    ax.set_ylabel("" if horizontal else eixo)
    ax.grid(axis="x" if horizontal else "y", alpha=0.3)
    if not horizontal:
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    fig.tight_layout()
    return fig


def idade(df):
    fig, ax = plt.subplots(figsize=(10, 6))
    validos = df.dropna(subset=["V2009", pnad.PESO])
    trimestres = max(df["Periodo"].nunique(), 1)
    ax.hist(validos["V2009"], bins=range(0, 111, 5), weights=validos[pnad.PESO] / trimestres,
            color=COR, edgecolor="black")
    ax.set_title("Distribuição de idade")
    ax.set_xlabel("Idade (anos)")
    ax.set_ylabel("Pessoas (estimativa)")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    return fig


def todos(df):
    """Gera pares (nome_do_arquivo, função que cria a figura), pulando dados vazios."""
    def mediana(grupo):
        return pnad.renda_por_grupo(df, grupo)["Mediana"]

    faixas = pnad.populacao(df, "Faixa_Renda").reindex(pnad.FAIXAS, fill_value=0)
    itens = [
        ("faixas_rendimento", faixas, "População de 14+ por faixa de renda", "Pessoas", False),
        ("mediana_sexo", mediana("Sexo"), "Renda mediana por sexo", "R$", False),
        ("mediana_raca", mediana("Raca").sort_values(), "Renda mediana por cor ou raça", "R$", True),
        ("mediana_instrucao", mediana("Instrucao"), "Renda mediana por curso mais elevado", "R$", False),
        ("populacao_instrucao", pnad.populacao(df, "Instrucao"), "Curso mais elevado frequentado",
         "Pessoas", False),
        ("populacao_raca", pnad.populacao(df, "Raca"), "População por cor ou raça", "Pessoas", False),
        ("setores_ocupacao", pnad.populacao(df, "Setor").sort_values().tail(20),
         "20 setores com mais pessoas",
         "Pessoas", True),
        ("setores_renda", mediana("Setor").sort_values().tail(10), "10 setores com maior renda mediana",
         "R$", True),
        ("horas_habituais", df.dropna(subset=["V4039"]).pipe(
            lambda d: pnad.populacao(d.assign(Horas=(d["V4039"] // 10 * 10).astype(int)), "Horas")),
         "Horas habituais por semana (classes de 10 h)", "Pessoas", False),
    ]
    for nome, serie, titulo, eixo, horizontal in itens:
        if not serie.empty:
            yield nome, barras(serie, titulo, eixo, horizontal)
    if df["V2009"].notna().any():
        yield "idade", idade(df)
