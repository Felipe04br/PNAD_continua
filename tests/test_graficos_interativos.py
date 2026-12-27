import pytest
from apoio import bruto

from pnad_continua import estatisticas as pnad
from pnad_continua import graficos_interativos, indicadores


def test_grafico_interativo_mostra_os_valores_da_tabela():
    n = 40
    df = pnad.preparar(bruto(
        V2009=[30] * (2 * n), V2007=[1] * n + [2] * n, V403412=[3000] * n + [2000] * n,
        V3009A=[12] * n + [7] * n, V4013=["86001"] * (2 * n), V4039=[40] * (2 * n),
    ))
    for indicador in indicadores.calcular(df):
        if indicador.tipo != "barra":
            continue
        barra = graficos_interativos.figura(indicador).data[0]
        valores = barra.x if indicador.horizontal else barra.y
        categorias = barra.y if indicador.horizontal else barra.x
        assert list(valores) == pytest.approx(indicador.serie.tolist()), indicador.chave
        assert list(categorias) == [str(c) for c in indicador.serie.index]
