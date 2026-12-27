"""Gera o relatório Excel por trimestre, por ano e do total do banco."""
import argparse
import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from openpyxl.drawing.image import Image
from openpyxl.utils import get_column_letter

from pnad_continua import estatisticas as pnad
from pnad_continua import graficos, indicadores

NUMERICAS = {"Idade": "V2009", "Horas habituais": "V4039", "Horas efetivas": "V4039C",
             "Renda do trabalho": "Renda"}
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


def salvar(df, destino):
    """Grava as tabelas por período e uma aba com tabela e gráfico para cada indicador."""
    numericas, categoricas = gerar_relatorio(df)
    with pd.ExcelWriter(destino, engine="openpyxl") as excel:
        indicadores.resumo(df).to_excel(excel, sheet_name="Resumo")
        numericas.to_excel(excel, sheet_name="Numéricas", index=False)
        categoricas.to_excel(excel, sheet_name="Categóricas", index=False)
        for indicador in indicadores.calcular(df):
            indicador.tabela.to_excel(excel, sheet_name=indicador.chave, startrow=3)
            aba = excel.sheets[indicador.chave]
            aba["A1"], aba["A2"] = indicador.titulo, indicador.base
            aba.column_dimensions["A"].width = 45
            for letra in "BCDEFGH"[: len(indicador.tabela.columns)]:
                aba.column_dimensions[letra].width = 14
            figura = graficos.figura(indicador)
            imagem = io.BytesIO()
            figura.savefig(imagem, format="png", dpi=80)
            plt.close(figura)
            depois = get_column_letter(len(indicador.tabela.columns) + 3)
            aba.add_image(Image(imagem), f"{depois}2")  # ao lado, sem cobrir a tabela


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pnad relatorio", description=__doc__)
    parser.add_argument("--csv", type=Path, default=pnad.CSV_PADRAO)
    parser.add_argument("--saida", type=Path, default=Path("Relatorio_PNAD_Segmentado.xlsx"))
    args = parser.parse_args(argv)

    salvar(pnad.carregar(args.csv), args.saida)
    print(f"Relatório gerado em {args.saida.resolve()}")
