import numpy as np
from apoio import bruto

from pnad_continua import estatisticas as pnad
from pnad_continua.relatorio import gerar_relatorio


def total(numericas, variavel):
    filtro = (numericas["Tipo_Registro"] == "Total do Banco") & (numericas["Variável"] == variavel)
    return numericas[filtro].iloc[0]


def test_media_moda_e_mediana_usam_os_pesos():
    df = pnad.preparar(bruto(V2009=[20, 40], V1028=[1.0, 3.0]))
    idade = total(gerar_relatorio(df)[0], "Idade")
    assert (idade["Média"], idade["Mediana"], idade["Moda"]) == (35, 40, 40)


def test_variavel_totalmente_nula_nao_quebra():
    df = pnad.preparar(bruto(V4039=[np.nan, np.nan]))
    horas = total(gerar_relatorio(df)[0], "Horas habituais")
    assert horas["Registros"] == 0
    assert np.isnan(horas["Média"])
