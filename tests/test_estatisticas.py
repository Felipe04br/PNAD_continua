import numpy as np
import pytest
from apoio import montar_banco

from pnad_continua import banco, extracao, graficos
from pnad_continua.relatorio import gerar_relatorio


def test_quantil_e_media_respeitam_pesos(tmp_path):
    con = montar_banco(tmp_path, V403412=[10, 20], V1028=[1.0, 9.0])
    linha = banco.estatisticas(con, "renda").iloc[0]
    assert linha["Mediana"] == 20
    assert linha["Média"] == pytest.approx(19)


def test_salario_minimo_por_periodo(tmp_path):
    con = montar_banco(tmp_path, Ano=[2023, 2023, 2025], Trimestre=[1, 2, 1], V403412=[1, 1, 1])
    valores = con.execute("SELECT salario_minimo FROM base ORDER BY Ano, Trimestre").fetchall()
    assert [v for (v,) in valores] == [1302, 1320, 1518]


def test_rotulos_renda_e_setor(tmp_path):
    con = montar_banco(tmp_path, V3009A=["12", None], V403412=[2000, None], V405112=[500, None],
                       V4013=["01101", None], V2009=[30, 8])
    df = con.execute("SELECT Instrucao, renda, Setor FROM base ORDER BY idade DESC").df()
    assert df["Instrucao"].tolist() == ["Superior (graduação)", "Não se aplica (inclui quem estuda)"]
    assert df["renda"].tolist() == [2500, 0]
    assert df["Setor"].iloc[0].startswith("AGRICULTURA")
    assert df["Setor"].isna().tolist() == [False, True]


def test_escolhe_arquivo_pelo_nome():
    arquivos = ["PNADC_022024_20240815.zip", "PNADC_022024_20250101.zip"]
    assert extracao.escolher_arquivo(arquivos, 2024, 2) == arquivos[1]
    with pytest.raises(FileNotFoundError):
        extracao.escolher_arquivo(arquivos, 2024, 1)


def total(numericas, variavel):
    filtro = (numericas["Tipo_Registro"] == "Total do Banco") & (numericas["Variável"] == variavel)
    return numericas[filtro].iloc[0]


def test_media_moda_e_mediana_usam_os_pesos(tmp_path):
    con = montar_banco(tmp_path, V2009=[20, 40], V1028=[1.0, 3.0])
    idade = total(gerar_relatorio(con)[0], "Idade")
    assert (idade["Média"], idade["Mediana"], idade["Moda"]) == (35, 40, 40)


def test_variavel_totalmente_nula_nao_quebra(tmp_path):
    con = montar_banco(tmp_path, V4039=[None, None])
    horas = total(gerar_relatorio(con)[0], "Horas habituais")
    assert horas["Registros"] == 0
    assert np.isnan(horas["Média"])


def test_gera_figuras_sem_atividade_informada(tmp_path):
    con = montar_banco(tmp_path, V2009=[30] * 40, V403412=[2000] * 40, V2007=[1] * 40)
    nomes = [nome for nome, _ in graficos.todos(con)]
    graficos.plt.close("all")
    assert {"idade", "faixas_rendimento", "mediana_sexo"} <= set(nomes)
    assert "setores_renda" not in nomes
