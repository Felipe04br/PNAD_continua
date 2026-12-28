import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pytest
from apoio import montar_banco

from pnad_continua import destaques, graficos, graficos_interativos, indicadores


def amostra(pasta, **extra):
    n = 50
    base = dict(
        V2009=[30] * (2 * n), V2007=[1] * n + [2] * n, V403412=[4000] * n + [3000] * n,
        V3009A=[12] * (2 * n), V4013=["86001"] * (2 * n), V4039=[40] * (2 * n),
        V4039C=[35] * (2 * n), V2010=[1] * n + [4] * n,
    )
    base.update(extra)
    return montar_banco(pasta, **base)


def por_chave(con):
    return {i.chave: i for i in indicadores.calcular(con)}


def test_renda_por_hora_usa_horas_efetivas(tmp_path):
    tabela = por_chave(amostra(tmp_path))["hora_sexo"].tabela
    assert tabela.loc["Homem", "Mediana"] == pytest.approx(4000 / 150)  # 35 h/semana = 150 h/mês


def test_razao_entre_sexos_no_mesmo_curso(tmp_path):
    tabela = por_chave(amostra(tmp_path))["razao_sexo_instrucao"].tabela
    assert tabela.loc["Superior (graduação)", "Percentual"] == 75


def test_decimos_somam_cem_e_respeitam_igualdade(tmp_path):
    tabela = indicadores.decimos_de_renda(amostra(tmp_path, V403412=[2000] * 100))
    assert tabela["Percentual"].tolist() == pytest.approx([10] * 10)


def test_participacao_feminina_e_saude(tmp_path):
    itens = por_chave(amostra(tmp_path))
    assert itens["mulheres_setor"].tabela["Percentual"].tolist() == [50]
    assert itens["saude_comparacao"].tabela.index.tolist() == ["Saúde humana"]


def test_destaques_nas_cinco_abas(tmp_path):
    frases = destaques.gerar(indicadores.calcular(amostra(tmp_path)))
    assert any("75%" in f for f in frases["Desigualdade"])


def test_sem_dados_de_renda_nao_quebra(tmp_path):
    con = amostra(tmp_path, V403412=[None] * 100)
    assert not destaques.gerar(indicadores.calcular(con))["Desigualdade"]


def test_gini_zero_na_igualdade_e_alto_na_concentracao(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    _, igual = indicadores.lorenz(amostra(tmp_path / "a", V403412=[2000] * 100))
    _, concentrado = indicadores.lorenz(amostra(tmp_path / "b", V403412=[1] * 99 + [100000]))
    assert igual == pytest.approx(0, abs=1e-9)
    assert concentrado > 0.95


def test_todos_os_tipos_desenham_nas_duas_bibliotecas(tmp_path):
    con = amostra(tmp_path, Trimestre=[1, 2] * 50)
    itens = por_chave(con)
    tipos = {i.tipo for i in itens.values()}
    assert tipos == {"barra", "linha", "empilhada", "piramide", "dispersao", "calor", "lorenz"}
    for item in itens.values():
        assert graficos_interativos.figura(item).data, item.chave
        plt.close(graficos.figura(item))


def test_grafico_interativo_mostra_os_valores_da_tabela(tmp_path):
    for indicador in indicadores.calcular(amostra(tmp_path)):
        if indicador.tipo != "barra":
            continue
        barra = graficos_interativos.figura(indicador).data[0]
        valores = barra.x if indicador.horizontal else barra.y
        categorias = barra.y if indicador.horizontal else barra.x
        assert list(valores) == pytest.approx(indicador.serie.tolist()), indicador.chave
        assert list(categorias) == [str(c) for c in indicador.serie.index]


def test_piramide_soma_a_populacao(tmp_path):
    total = por_chave(amostra(tmp_path))["piramide_etaria"].tabela.to_numpy().sum()
    assert total == pytest.approx(100)


def test_faixas_por_curso_somam_cem(tmp_path):
    tabela = por_chave(amostra(tmp_path))["faixas_por_curso"].tabela
    assert tabela.sum(axis=1).tolist() == pytest.approx([100])


def test_escolaridade_segue_a_ordem_do_ensino(tmp_path):
    con = amostra(tmp_path, V3009A=["12"] * 50 + ["07"] * 50)
    tabela = por_chave(con)["mediana_instrucao"].tabela
    assert tabela.index.tolist() == ["Fundamental regular", "Superior (graduação)"]
