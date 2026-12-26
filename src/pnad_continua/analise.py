"""Imprime as tabelas descritivas e salva os gráficos em PNG."""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # funciona sem tela (Codespaces, servidor)
import matplotlib.pyplot as plt
import pandas as pd

from pnad_continua import estatisticas as pnad
from pnad_continua import graficos, indicadores


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pnad analise", description=__doc__)
    parser.add_argument("--csv", type=Path, default=pnad.CSV_PADRAO)
    parser.add_argument("--saida", type=Path, default=Path("graficos"))
    args = parser.parse_args(argv)

    df = pnad.carregar(args.csv)
    pd.options.display.float_format = "{:,.2f}".format

    print("\n--- Estatísticas ponderadas ---")
    print(indicadores.resumo(df))
    args.saida.mkdir(parents=True, exist_ok=True)
    for indicador in indicadores.calcular(df):
        print(f"\n--- {indicador.titulo} ({indicador.base}) ---")
        print(indicador.tabela)
        figura = graficos.figura(indicador)
        figura.savefig(args.saida / f"{indicador.chave}.png", dpi=120)
        plt.close(figura)
    print(f"\nGráficos salvos em {args.saida.resolve()}")
