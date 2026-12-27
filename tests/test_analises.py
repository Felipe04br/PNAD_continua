import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import pytest
from apoio import bruto

from pnad_continua import destaques, graficos, graficos_interativos, indicadores
from pnad_continua import estatisticas as pnad


def amostra(**extra):
    n = 50
    base = dict(
        V2009=[30] * (2 * n), V2007=[1] * n + [2] * n, V403412=[4000] * n + [3000] * n,
        V3009A=[12] * (2 * n), V4013=["86001"] * (2 * n), V4039=[40] * (2 * n),
        V4039C=[35] * (2 * n), V2010=[1] * n + [4] * n,
    )
    base.update(extra)
    return pnad.preparar(bruto(**base))


def por_chave(df):
    return {i.chave: i for i in indicadores.calcular(df)}


def test_renda_por_hora_usa_horas_efetivas():
    tabela = por_chave(amostra())["hora_sexo"].tabela
    assert tabela.loc["Homem", "Mediana"] == pytest.approx(4000 / 150)  # 35 h/semana = 150 h/mês


def test_razao_entre_sexos_no_mesmo_curso():
    tabela = por_chave(amostra())["razao_sexo_instrucao"].tabela
    assert tabela.loc["Superior (graduação)", "Percentual"] == 75


def test_decimos_somam_cem_e_respeitam_igualdade():
    tabela = indicadores.decimos_de_renda(amostra(V403412=[2000] * 100))
    assert tabela["Percentual"].tolist() == pytest.approx([10] * 10)


def test_participacao_feminina_e_saude():
    itens = por_chave(amostra())
    assert itens["mulheres_setor"].tabela["Percentual"].tolist() == [50]
    assert itens["saude_comparacao"].tabela.index.tolist() == ["Saúde humana"]


def test_destaques_nas_cinco_abas():
    frases = destaques.gerar(indicadores.calcular(amostra()))
    assert len(frases) == 5
    assert "40,0%" not in " ".join(frases["Renda"])
    assert any("75%" in f for f in frases["Desigualdade"])
    assert pd.notna(frases["Desigualdade"]).all()


def test_sem_dados_de_renda_nao_quebra():
    df = amostra(V403412=[None] * 100)
    frases = destaques.gerar(indicadores.calcular(df))
    assert not frases["Desigualdade"]


def test_gini_zero_na_igualdade_e_alto_na_concentracao():
    _, igual = indicadores.lorenz(amostra(V403412=[2000] * 100))
    _, concentrado = indicadores.lorenz(amostra(V403412=[1] * 99 + [100000]))
    assert igual == pytest.approx(0, abs=1e-9)
    assert concentrado > 0.95


def test_novos_graficos_desenham_nas_duas_bibliotecas():
    df = pd.concat([amostra(), amostra(Trimestre=[2] * 100)], ignore_index=True)
    df["Periodo"] = "2024 T" + df["Trimestre"].astype(str)
    itens = por_chave(df)
    tipos = {i.tipo for i in itens.values()}
    assert tipos == {"barra", "linha", "empilhada", "piramide", "dispersao", "calor", "lorenz"}
    for item in itens.values():
        assert graficos_interativos.figura(item).data, item.chave
        plt.close(graficos.figura(item))


def test_piramide_soma_a_populacao():
    df = amostra()
    total = por_chave(df)["piramide_etaria"].tabela.to_numpy().sum()
    assert total == pytest.approx(df["V1028"].sum())


def test_faixas_por_curso_somam_cem():
    tabela = por_chave(amostra())["faixas_por_curso"].tabela
    assert tabela.sum(axis=1).tolist() == pytest.approx([100])
