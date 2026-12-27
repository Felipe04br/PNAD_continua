"""Desenha os indicadores; não faz cálculos próprios."""
import matplotlib.pyplot as plt

from pnad_continua import indicadores

COR = "#20B2AA"


def _titulo(ax, indicador):
    ax.set_title(f"{indicador.titulo}\n{indicador.base}", fontsize=11)


def _linha(ax, ind):
    ind.tabela.plot(ax=ax, marker="o")
    ax.set_xticks(range(len(ind.tabela)), [str(i) for i in ind.tabela.index], rotation=45)
    ax.set_xlabel("")
    ax.set_ylabel(ind.eixo)


def _empilhada(ax, ind):
    ind.tabela.plot(kind="barh", stacked=True, ax=ax, colormap="viridis")
    ax.invert_yaxis()  # mesma ordem do dashboard
    ax.set_xlabel("% das pessoas de cada curso")
    ax.set_ylabel("")
    ax.legend(loc="upper center", bbox_to_anchor=(0.4, -0.1), ncol=4, fontsize=8)


def _piramide(ax, ind):
    for sexo, sinal, cor in [("Homem", -1, COR), ("Mulher", 1, "#E07A5F")]:
        if sexo in ind.tabela:
            ax.barh(ind.tabela.index, sinal * ind.tabela[sexo], color=cor, label=sexo)
    ax.xaxis.set_major_formatter(lambda v, _: f"{abs(v):,.0f}".replace(",", "."))
    ax.set_xlabel(ind.eixo)
    ax.legend()


def _dispersao(ax, ind):
    t = ind.tabela
    ax.scatter(t["Mulheres (%)"], t["Mediana"], s=1500 * t["Pessoas"] / t["Pessoas"].max(),
               color=COR, alpha=0.6, edgecolor="black")
    for nome, linha in t.nlargest(5, "Pessoas").iterrows():
        ax.annotate(nome[:30].capitalize(), (linha["Mulheres (%)"], linha["Mediana"]), fontsize=8)
    ax.margins(0.12)  # evita cortar os círculos
    ax.set_xlabel("Mulheres no setor (%)")
    ax.set_ylabel("Renda mediana (R$)")


def _calor(ax, ind):
    t = ind.tabela
    ax.imshow(t.to_numpy(dtype=float), cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(len(t.columns)), t.columns)
    ax.set_yticks(range(len(t.index)), t.index)
    meio = (t.min().min() + t.max().max()) / 2
    for i, linha in enumerate(t.to_numpy(dtype=float)):
        for j, valor in enumerate(linha):
            if valor == valor:  # pula células vazias
                ax.text(j, i, f"R$ {valor:,.0f}".replace(",", "."), ha="center", va="center",
                        color="white" if valor > meio else "black")


def _lorenz(ax, ind):
    ax.plot(ind.tabela.index, ind.tabela["Renda acumulada"], color=COR, label="Distribuição real")
    ax.plot([0, 100], [0, 100], "--", color="gray", label="Igualdade perfeita")
    ax.set_xlabel("% da população (da menor para a maior renda)")
    ax.set_ylabel("% da renda total")
    ax.legend()


ESPECIAIS = {"linha": _linha, "empilhada": _empilhada, "piramide": _piramide,
             "dispersao": _dispersao, "calor": _calor, "lorenz": _lorenz}


def figura(indicador):
    fig, ax = plt.subplots(figsize=(10, 6))
    if indicador.tipo in ESPECIAIS:
        ESPECIAIS[indicador.tipo](ax, indicador)
        _titulo(ax, indicador)
        fig.tight_layout()
        return fig
    horizontal = indicador.horizontal
    indicador.serie.plot(kind="barh" if horizontal else "bar", color=COR, edgecolor="black", ax=ax)
    eixo = indicador.eixo
    ax.set_title(f"{indicador.titulo}\n{indicador.base}", fontsize=11)
    ax.set_xlabel(eixo if horizontal else "")
    ax.set_ylabel("" if horizontal else eixo)
    ax.grid(axis="x" if horizontal else "y", alpha=0.3)
    if not horizontal:
        plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    fig.tight_layout()
    return fig


def todos(df):
    """Gera pares (chave, figura)."""
    for indicador in indicadores.calcular(df):
        yield indicador.chave, figura(indicador)
