"""Desenha os indicadores; não faz cálculos próprios."""
import matplotlib.pyplot as plt

from pnad_continua import indicadores

COR = "#20B2AA"


def figura(indicador):
    fig, ax = plt.subplots(figsize=(10, 6))
    horizontal = indicador.horizontal
    indicador.serie.plot(kind="barh" if horizontal else "bar", color=COR, edgecolor="black", ax=ax)
    eixo = "R$" if indicador.coluna == "Mediana" else "Pessoas (estimativa)"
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
