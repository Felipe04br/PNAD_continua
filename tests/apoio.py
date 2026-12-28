"""Geradores de dados fictícios usados nos testes."""
import random
import zipfile

from pnad_continua import banco, extracao
from pnad_continua.layout import LAYOUT


def linha(**valores):
    texto = [" "] * 400
    for nome, inicio, tamanho in LAYOUT:
        if nome in valores:
            texto[inicio - 1:inicio - 1 + tamanho] = str(valores[nome]).rjust(tamanho)
    return "".join(texto)


def linhas_aleatorias(ano, trimestre, ufs=("29", "26"), n=600, semente=1):
    sorteio = random.Random(semente + ano * 10 + trimestre)
    return [linha(
        Ano=ano, Trimestre=trimestre, UF=(uf := sorteio.choice(ufs)),
        Capital=sorteio.choice([uf, ""]), V1028=f"{sorteio.uniform(50, 400):.8f}",
        V2007=sorteio.choice([1, 2]), V2009=sorteio.randint(0, 90), V2010=sorteio.choice([1, 2, 4]),
        V3009A=sorteio.choice(["07", "10", "12", ""]),
        V4013=sorteio.choice(["01101", "48071", "86001", "86002", ""]),
        V4039=sorteio.choice(["040", "020", ""]),
        V403412=sorteio.choice(["00001500", "00002500", "00004000", ""]),
    ) for _ in range(n)]


def criar_zip(caminho, linhas):
    with zipfile.ZipFile(caminho, "w") as z:
        z.writestr("dados.txt", "\n".join(linhas) + "\n")
    return caminho


def montar_banco(pasta, **colunas):
    """Passa colunas brutas pelo mesmo caminho da extração e abre o banco gerado."""
    n = len(next(iter(colunas.values())))
    base = dict(Ano=[2024] * n, Trimestre=[1] * n, UF=["29"] * n, V1028=[1.0] * n, V2009=[30] * n)
    base.update(colunas)
    linhas = [linha(**{c: v[i] for c, v in base.items() if v[i] is not None}) for i in range(n)]
    zip_ = criar_zip(pasta / "dados.zip", linhas)
    extracao.zip_para_parquet(zip_, pasta / "dados.parquet", [])
    banco.construir([pasta / "dados.parquet"], pasta / "pnad.duckdb")
    return banco.abrir(pasta / "pnad.duckdb")
