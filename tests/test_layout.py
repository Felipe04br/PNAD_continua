from pnad_continua import estatisticas as pnad
from pnad_continua.layout import LAYOUT


def test_campos_sem_sobreposicao():
    intervalos = sorted((inicio, inicio + tamanho) for _, inicio, tamanho in LAYOUT)
    assert all(fim <= proximo for (_, fim), (proximo, _) in zip(intervalos, intervalos[1:], strict=False))


def test_nomes_unicos_e_colunas_usadas_presentes():
    nomes = [nome for nome, _, _ in LAYOUT]
    assert len(nomes) == len(set(nomes)) == 77
    assert set(pnad.COLUNAS) <= set(nomes)


def test_posicoes_dos_campos_criticos():
    """Protege contra alteração acidental; não substitui o dicionário do IBGE."""
    posicoes = {nome: (inicio, tamanho) for nome, inicio, tamanho in LAYOUT}
    assert posicoes["UF"] == (6, 2)
    assert posicoes["V1028"] == (50, 15)
    assert posicoes["V4013"] == (158, 5)
