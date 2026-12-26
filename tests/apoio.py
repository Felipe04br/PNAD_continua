"""Geradores de dados fictícios usados nos testes."""
import numpy as np
import pandas as pd

from pnad_continua import estatisticas as pnad
from pnad_continua.layout import LAYOUT


def linha(**valores):
    texto = [" "] * 400
    for nome, inicio, tamanho in LAYOUT:
        if nome in valores:
            texto[inicio - 1:inicio - 1 + tamanho] = str(valores[nome]).rjust(tamanho)
    return "".join(texto)


def bruto(**colunas):
    n = len(next(iter(colunas.values())))
    base = {c: [np.nan] * n for c in pnad.COLUNAS}
    base.update(Ano=[2024] * n, Trimestre=[1] * n, V1028=[1.0] * n, V2009=[30] * n)
    base.update(colunas)
    return pd.DataFrame(base)
