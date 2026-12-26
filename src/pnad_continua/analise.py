"""Imprime as tabelas descritivas e salva os gráficos em PNG."""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # funciona sem tela (Codespaces, servidor)
import matplotlib.pyplot as plt
import pandas as pd

from pnad_continua import estatisticas as pnad
from pnad_continua import graficos


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pnad analise", description=__doc__)
    parser.add_argument("--csv", type=Path, default=pnad.CSV_PADRAO)
    parser.add_argument("--saida", type=Path, default=Path("graficos"))
    args = parser.parse_args(argv)

    df = pnad.carregar(args.csv)
    pd.options.display.float_format = "{:,.2f}".format

    gerais = {
        "Idade": pnad.estatisticas(df, "V2009"),
        "Horas habituais": pnad.estatisticas(df, "V4039"),
        "Horas efetivas": pnad.estatisticas(df, "V4039C"),
        "Renda do trabalho (> 0)": pnad.estatisticas(pnad.com_renda(df), "Renda"),
    }
    print("\n--- Estatísticas ponderadas ---")
    print(pd.DataFrame(gerais).T)
    for titulo, grupo in [("sexo", "Sexo"), ("cor ou raça", "Raca"),
                          ("curso mais elevado", "Instrucao"), ("setor", "Setor")]:
        print(f"\n--- Renda do trabalho por {titulo} ---")
        print(pnad.renda_por_grupo(df, grupo))

    args.saida.mkdir(parents=True, exist_ok=True)
    for nome, figura in graficos.todos(df):
        figura.savefig(args.saida / f"{nome}.png", dpi=120)
        plt.close(figura)
    print(f"\nGráficos salvos em {args.saida.resolve()}")
