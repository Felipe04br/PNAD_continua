import zipfile

import pandas as pd
import pytest
from apoio import bruto, linha

from pnad_continua import estatisticas as pnad
from pnad_continua import extracao
from pnad_continua.relatorio import gerar_relatorio


def test_quantil_respeita_pesos():
    assert pnad.quantil(pd.Series([10, 20]), pd.Series([1, 9]), 0.5) == 20


def test_media_ponderada():
    df = pd.DataFrame({"x": [10, 20], "V1028": [1, 3]})
    assert pnad.estatisticas(df, "x")["Média"] == 17.5


def test_salario_minimo_por_periodo():
    sm = pnad.salario_minimo(pd.Series([2023, 2023, 2025]), pd.Series([1, 2, 1]))
    assert sm.tolist() == [1302, 1320, 1518]


def test_preparar_rotulos_renda_e_setor():
    df = pnad.preparar(bruto(V3009A=["12", None], V403412=[2000, None],
                             V405112=[500, None], V4013=["01101", None], V2009=[30, 8]))
    assert df["Instrucao"].tolist() == ["Superior (graduação)", pnad.SEM_INSTRUCAO]
    assert df["Renda"].tolist() == [2500, 0]
    assert df["Setor"].iloc[0].startswith("AGRICULTURA")
    assert pd.isna(df["Setor"].iloc[1]) and pd.isna(df["Faixa_Renda"].iloc[1])


def test_escolhe_arquivo_pelo_nome():
    arquivos = ["PNADC_022024_20240815.zip", "PNADC_022024_20250101.zip"]
    assert extracao.escolher_arquivo(arquivos, 2024, 2) == arquivos[1]
    with pytest.raises(FileNotFoundError):
        extracao.escolher_arquivo(arquivos, 2024, 1)


def test_do_zip_ao_relatorio(tmp_path):
    linhas = [linha(Ano=2024, Trimestre=1, UF=uf, V1028="00000100.50000", V2007=1, V2009=40,
                    V2010=4, V3009A="10", V4013="01101", V4039="040", V403412="00002000")
              for uf in ("29", "29", "35")]
    caminho = tmp_path / "PNADC_012024.zip"
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("PNADC_012024.txt", "\n".join(linhas) + "\n")
    df = extracao.classificar(extracao.ler_zip(caminho, "29"))
    csv = tmp_path / "banco.csv"
    df.to_csv(csv, index=False)

    lido = pnad.carregar(csv)
    assert len(lido) == 2
    assert lido["V4013"].iloc[0] == "01101"  # zero à esquerda preservado
    assert lido["V1028"].iloc[0] == 100.5
    numericas, categoricas = gerar_relatorio(lido)
    assert set(numericas["Tipo_Registro"]) == {"Trimestral", "Consolidado Anual", "Total do Banco"}
    assert (categoricas["Percentual"] == 100).all()
