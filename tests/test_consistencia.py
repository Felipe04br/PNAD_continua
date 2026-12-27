import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import pytest
from apoio import bruto

from pnad_continua import estatisticas as pnad
from pnad_continua import graficos, indicadores
from pnad_continua.relatorio import salvar


@pytest.fixture
def df():
    n = 40
    return pnad.preparar(bruto(
        V2009=[30] * (2 * n), V2007=[1] * n + [2] * n, V403412=[3000] * n + [2000] * n,
        V3009A=[12] * n + [7] * n, V1028=[2.0] * (2 * n),
    ))


def test_grafico_mostra_os_valores_da_tabela(df):
    for indicador in indicadores.calcular(df):
        if indicador.tipo != "barra":
            continue
        figura = graficos.figura(indicador)
        barras = figura.axes[0].patches
        valores = [b.get_width() if indicador.horizontal else b.get_height() for b in barras]
        plt.close(figura)
        assert valores == pytest.approx(indicador.serie.tolist()), indicador.chave


def test_excel_tem_os_mesmos_numeros(df, tmp_path):
    destino = tmp_path / "r.xlsx"
    salvar(df, destino)
    for indicador in indicadores.calcular(df):
        lido = pd.read_excel(destino, sheet_name=indicador.chave, skiprows=3, index_col=0)
        assert lido[indicador.coluna].tolist() == pytest.approx(indicador.tabela[indicador.coluna].tolist())


def test_escolaridade_segue_a_ordem_do_ensino(df):
    tabela = {i.chave: i for i in indicadores.calcular(df)}["mediana_instrucao"].tabela
    assert tabela.index.tolist() == ["Fundamental regular", "Superior (graduação)"]
