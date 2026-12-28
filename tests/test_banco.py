"""Confere o SQL contra um cálculo independente, feito em pandas/numpy."""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest
from apoio import criar_zip, linha, linhas_aleatorias

from pnad_continua import banco, destaques, extracao, graficos, graficos_interativos, indicadores, rotulos
from pnad_continua.cli import main
from pnad_continua.relatorio import gerar_relatorio, salvar


@pytest.fixture(scope="module")
def pasta(tmp_path_factory):
    raiz = tmp_path_factory.mktemp("dados")
    parquet = raiz / "parquet"
    parquet.mkdir()
    for tri in (1, 2):
        arquivo = criar_zip(raiz / f"{tri}.zip", linhas_aleatorias(2024, tri))
        extracao.zip_para_parquet(arquivo, parquet / f"pnad_2024T{tri}.parquet", [])
    return parquet


@pytest.fixture(scope="module")
def con(pasta):
    destino = pasta.parent / "pnad.duckdb"
    banco.construir(sorted(pasta.glob("*.parquet")), destino)
    return banco.abrir(destino)


@pytest.fixture(scope="module")
def df(con):
    return con.execute("SELECT * FROM base").df()


def mediana(dados, coluna):
    ordenado = dados.sort_values(coluna)
    acumulado = ordenado["peso"].cumsum()
    return ordenado[coluna].iloc[np.searchsorted(acumulado, 0.5 * acumulado.iloc[-1])]


def test_estatisticas_iguais_ao_calculo_independente(con, df):
    sql = banco.estatisticas(con, "renda", ("Sexo",), "renda > 0").set_index("Sexo")
    for sexo, parte in df[df["renda"] > 0].groupby("Sexo"):
        media = np.average(parte["renda"], weights=parte["peso"])
        desvio = np.sqrt(np.average((parte["renda"] - media) ** 2, weights=parte["peso"]))
        assert sql.loc[sexo, "Média"] == pytest.approx(media)
        assert sql.loc[sexo, "Desvio-padrão"] == pytest.approx(desvio)
        assert sql.loc[sexo, "Mediana"] == mediana(parte, "renda")


def test_populacao_e_media_por_trimestre(con, df):
    total = banco.populacao(con, "Sexo")["Pessoas"].sum()
    assert total == pytest.approx(df["peso"].sum() / 2)


def test_filtros(con, df):
    cursor = banco.filtrar(con, {"UF": ["BA"], "Sexo": ["Mulher"]}, (18, 60))
    esperado = df[(df["UF"] == "BA") & (df["Sexo"] == "Mulher") & df["idade"].between(18, 60)]
    assert cursor.execute("SELECT COUNT(*) FROM recorte").fetchone()[0] == len(esperado)
    vazio = banco.filtrar(con, {"UF": []})
    assert vazio.execute("SELECT COUNT(*) FROM recorte").fetchone()[0] == 0


def test_sem_banco_nao_funciona(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(rotulos, "BANCO", tmp_path / "nada.duckdb")
    with pytest.raises(banco.BancoIndisponivel):
        banco.abrir()
    assert main(["analise", "--saida", str(tmp_path)]) == 1
    assert "pnad extrair" in capsys.readouterr().err
    (tmp_path / "nada.duckdb").write_text("arquivo corrompido")
    with pytest.raises(banco.BancoIndisponivel):
        banco.abrir()


@pytest.mark.parametrize("falha", [False, True])
def test_banco_so_e_gerado_com_extracao_completa(tmp_path, monkeypatch, falha):
    def baixar(ano, tri, pasta):
        if falha and tri == 2:
            raise OSError("conexão caiu")
        return criar_zip(tmp_path / f"{tri}.zip", linhas_aleatorias(ano, tri, n=50))

    monkeypatch.setattr(extracao, "baixar", baixar)
    destino = tmp_path / "pnad.duckdb"
    falhas = extracao.extrair([2024], [1, 2], [], tmp_path / "parquet", destino_banco=destino)
    assert falhas == (["2024 T2"] if falha else [])
    assert destino.exists() is not falha


def test_falha_na_construcao_preserva_o_banco_anterior(tmp_path, pasta):
    destino = tmp_path / "pnad.duckdb"
    banco.construir(sorted(pasta.glob("*.parquet")), destino)
    antes = destino.read_bytes()
    with pytest.raises(banco.duckdb.Error):
        banco.construir([tmp_path / "inexistente.parquet"], destino)
    assert destino.read_bytes() == antes
    assert not list(tmp_path.glob("*.parcial*"))


def test_graficos_mostram_as_tabelas(con):
    chaves = set()
    for indicador in indicadores.calcular(con):
        chaves.add(indicador.chave)
        figura = graficos.figura(indicador)
        assert graficos_interativos.figura(indicador).data, indicador.chave
        if indicador.tipo == "barra":
            barras = figura.axes[0].patches
            valores = [b.get_width() if indicador.horizontal else b.get_height() for b in barras]
            assert valores == pytest.approx(indicador.serie.tolist()), indicador.chave
        plt.close("all")
    esperadas = {"evolucao_renda", "evolucao_sexo", "renda_uf", "saude_renda", "renda_capital",
                 "lorenz", "piramide_etaria", "calor_raca_sexo", "setores_dispersao"}
    assert esperadas <= chaves


def test_relatorio_e_excel(con, tmp_path):
    numericas, categoricas = gerar_relatorio(con)
    assert set(numericas["Tipo_Registro"]) == {"Trimestral", "Consolidado Anual", "Total do Banco"}
    somas = categoricas.groupby(["Tipo_Registro", "Ano", "Trimestre", "Variável"], dropna=False)
    assert somas["Percentual"].sum().to_numpy() == pytest.approx(100, abs=0.05)
    destino = tmp_path / "r.xlsx"
    salvar(con, destino)
    for indicador in indicadores.calcular(con):
        lido = pd.read_excel(destino, sheet_name=indicador.chave, skiprows=3, index_col=0)
        coluna = indicador.coluna
        assert lido[coluna].tolist() == pytest.approx(indicador.tabela[coluna].tolist(), nan_ok=True)


def test_extracao_filtra_uf_e_preserva_zeros(tmp_path):
    arquivo = criar_zip(tmp_path / "a.zip", [
        linha(Ano=2024, Trimestre=1, UF=uf, V4013="01101", V1028="00000100.50000000")
        for uf in ("29", "29", "35")])
    destino = tmp_path / "x.parquet"
    assert extracao.zip_para_parquet(arquivo, destino, ["29"]) == 2
    assert extracao.ufs_do_parquet(destino) == {"29"}
    valor = banco.duckdb.connect().execute(f"SELECT V4013 FROM '{destino}'").fetchone()[0]
    assert valor == "01101"


def test_recusa_trimestres_com_ufs_diferentes(tmp_path):
    for tri, ufs in [(1, ("29",)), (2, ("26",))]:
        arquivo = criar_zip(tmp_path / f"{tri}.zip", linhas_aleatorias(2024, tri, ufs, 5))
        extracao.zip_para_parquet(arquivo, tmp_path / f"{tri}.parquet", [])
    with pytest.raises(ValueError, match="UFs diferentes"):
        banco.construir(sorted(tmp_path.glob("*.parquet")), tmp_path / "b.duckdb")


def test_consulta_sql_direta_apos_abrir(pasta, tmp_path):
    destino = tmp_path / "pnad.duckdb"
    banco.construir(sorted(pasta.glob("*.parquet")), destino)
    assert len(banco.abrir(destino).sql("SELECT UF, COUNT(*) FROM base GROUP BY UF").df()) == 2


def test_destaques_nas_cinco_frentes(con):
    frases = destaques.gerar(indicadores.calcular(con))
    assert len(frases) == 5 and all(frases.values())


def test_gini_zero_quando_todos_ganham_igual(tmp_path):
    linhas = [linha(Ano=2024, Trimestre=1, UF="29", V1028="100.0", V403412="00002000",
                    V4039C="035", V2007=1, V2009=30) for _ in range(40)]
    destino = tmp_path / "a.parquet"
    extracao.zip_para_parquet(criar_zip(tmp_path / "a.zip", linhas), destino, [])
    banco.construir([destino], tmp_path / "b.duckdb")
    con = banco.abrir(tmp_path / "b.duckdb")
    assert indicadores.lorenz(con)[1] == pytest.approx(0, abs=1e-9)
    assert indicadores.decimos_de_renda(con)["Percentual"].tolist() == pytest.approx([10] * 10)
    hora = {i.chave: i for i in indicadores.calcular(con)}["hora_sexo"].tabela
    assert hora.loc["Homem", "Mediana"] == pytest.approx(2000 / 150)
