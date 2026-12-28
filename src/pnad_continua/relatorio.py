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

from pnad_continua import banco, graficos, indicadores

NUMERICAS = {"Idade": ("idade", "TRUE"), "Horas habituais": ("horas", "TRUE"),
             "Horas efetivas": ("horas_efetivas", "TRUE"), "Renda do trabalho": ("renda", "renda > 0")}
CATEGORICAS = {"Sexo": "Sexo", "Cor ou raça": "Raca"}
# (tipo do registro, colunas de agrupamento, rótulos de Ano e Trimestre)
RECORTES = [("Trimestral", ("Ano", "Trimestre"), {}),
            ("Consolidado Anual", ("Ano",), {"Trimestre": "Todos"}),
            ("Total do Banco", (), {"Ano": "TOTAL", "Trimestre": "GERAL"})]


def gerar_relatorio(con):
    numericas, categoricas = [], []
    for tipo, grupos, fixos in RECORTES:
        chaves = "".join(f"{g}, " for g in grupos)
        particao = f"PARTITION BY {', '.join(grupos)}" if grupos else ""
        for rotulo, (coluna, onde) in NUMERICAS.items():
            tabela = banco.estatisticas(con, coluna, grupos, onde)
            moda = con.execute(f"""
                SELECT {chaves} {coluna} AS "Moda" FROM recorte
                WHERE {coluna} IS NOT NULL AND peso IS NOT NULL AND {onde}
                GROUP BY {chaves} {coluna}
                QUALIFY row_number() OVER ({particao} ORDER BY SUM(peso) DESC, {coluna}) = 1
            """).df()
            tabela = tabela.merge(moda, on=list(grupos)) if grupos else tabela.assign(
                Moda=moda["Moda"].iloc[0] if len(moda) else None)
            tabela = tabela[[*grupos, "Registros", "Média", "Mediana", "Moda"]]
            numericas.append(tabela.assign(Tipo_Registro=tipo, Variável=rotulo, **fixos))
        for rotulo, coluna in CATEGORICAS.items():
            tabela = con.execute(f"""
                SELECT {chaves} {coluna} AS "Categoria",
                       round(100 * SUM(peso) / SUM(SUM(peso)) OVER ({particao}), 2) AS "Percentual"
                FROM recorte WHERE peso IS NOT NULL
                GROUP BY {chaves} {coluna} ORDER BY {chaves} {coluna}
            """).df()
            maior = (tabela.groupby(list(grupos))["Percentual"].transform("max") if grupos
                     else tabela["Percentual"].max())
            tabela["É a moda"] = (tabela["Percentual"] == maior).map({True: "Sim", False: ""})
            categoricas.append(tabela.assign(Tipo_Registro=tipo, Variável=rotulo, **fixos))

    def juntar(partes):
        todas = pd.concat([p.astype(object) for p in partes], ignore_index=True)
        primeiras = ["Tipo_Registro", "Ano", "Trimestre", "Variável"]
        return todas[primeiras + [c for c in todas.columns if c not in primeiras]].infer_objects()

    return juntar(numericas), juntar(categoricas)


def salvar(con, destino):
    """Grava as tabelas por período e uma aba com tabela e gráfico para cada indicador."""
    numericas, categoricas = gerar_relatorio(con)
    with pd.ExcelWriter(destino, engine="openpyxl") as excel:
        indicadores.resumo(con).to_excel(excel, sheet_name="Resumo")
        numericas.to_excel(excel, sheet_name="Numéricas", index=False)
        categoricas.to_excel(excel, sheet_name="Categóricas", index=False)
        for indicador in indicadores.calcular(con):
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
    parser.add_argument("--banco", type=Path, help="padrão: data/pnad.duckdb")
    parser.add_argument("--saida", type=Path, default=Path("Relatorio_PNAD_Segmentado.xlsx"))
    args = parser.parse_args(argv)

    salvar(banco.abrir(args.banco), args.saida)
    print(f"Relatório gerado em {args.saida.resolve()}")
