import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from apoio import bruto

from pnad_continua import estatisticas as pnad
from pnad_continua import graficos


def test_gera_figuras():
    df = pnad.preparar(bruto(V2009=[30] * 40, V403412=[2000] * 40, V2007=[1] * 40))
    nomes = [nome for nome, _ in graficos.todos(df)]
    plt.close("all")
    assert {"idade", "faixas_rendimento", "mediana_sexo"} <= set(nomes)
    assert "setores_renda" not in nomes  # sem atividade informada
