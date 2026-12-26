"""Gera o relatório Excel por trimestre, por ano e do total do banco."""
import argparse
from pathlib import Path

import pandas as pd

from pnad_continua import estatisticas as pnad

NUMERICAS = {"Idade": "V2009", "Horas habituais": "V4039", "Renda do trabalho": "Renda"}
CATEGORICAS = {"Sexo": "Sexo", "Cor ou raça": "Raca"}


def recortes(df):
    for (ano, tri), parte in df.groupby(["Ano", "Trimestre"]):
        yield "Trimestral", ano, tri, parte
    for ano, parte in df.groupby("Ano"):
        yield "Consolidado Anual", ano, "Todos", parte
    yield "Total do Banco", "TOTAL", "GERAL", df


def gerar_relatorio(df):
    numericas, categoricas = [], []
    for tipo, ano, tri, parte in recortes(df):
        base = {"Tipo_Registro": tipo, "Ano": ano, "Trimestre": tri}
        for rotulo, coluna in NUMERICAS.items():
            dados = pnad.com_renda(parte) if coluna == "Renda" else parte
            e = pnad.estatisticas(dados, coluna)
            moda = dados.groupby(coluna)[pnad.PESO].sum()
            numericas.append({**base, "Variável": rotulo, "Registros": e["Registros"],
                              "Média": e["Média"], "Mediana": e["Mediana"],
                              "Moda": moda.idxmax() if not moda.empty else None})
        for rotulo, coluna in CATEGORICAS.items():
            pesos = parte.groupby(coluna)[pnad.PESO].sum()
            for categoria, peso in pesos.items():
                categoricas.append({**base, "Variável": rotulo, "Categoria": categoria,
                                    "Percentual": round(100 * peso / pesos.sum(), 2),
                                    "É a moda": "Sim" if categoria == pesos.idxmax() else ""})
    return pd.DataFrame(numericas), pd.DataFrame(categoricas)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pnad relatorio", description=__doc__)
    parser.add_argument("--csv", type=Path, default=pnad.CSV_PADRAO)
    parser.add_argument("--saida", type=Path, default=Path("Relatorio_PNAD_Segmentado.xlsx"))
    args = parser.parse_args(argv)

    numericas, categoricas = gerar_relatorio(pnad.carregar(args.csv))
    with pd.ExcelWriter(args.saida) as excel:
        numericas.to_excel(excel, sheet_name="Numéricas", index=False)
        categoricas.to_excel(excel, sheet_name="Categóricas", index=False)
    print(f"Relatório gerado em {args.saida.resolve()}")
