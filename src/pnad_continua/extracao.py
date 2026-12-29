"""Baixa os microdados e, se todos os trimestres derem certo, gera o banco DuckDB."""
import argparse
import ftplib
import shutil
import tempfile
import zipfile
from pathlib import Path

import duckdb

from pnad_continua import rotulos as r
from pnad_continua.banco import construir, literal
from pnad_continua.layout import LAYOUT

FTP_HOST = "ftp.ibge.gov.br"
FTP_PATH = ("/Trabalho_e_Rendimento/Pesquisa_Nacional_por_Amostra_de_Domicilios_continua/"
            "Trimestral/Microdados/{ano}/")
ANOS_PADRAO = [2023, 2024, 2025]


def escolher_arquivo(arquivos, ano, trimestre):
    prefixo = f"PNADC_{trimestre:02d}{ano}"
    candidatos = sorted(a for a in arquivos if a.startswith(prefixo) and a.endswith(".zip"))
    if not candidatos:
        raise FileNotFoundError(f"Não há arquivo para {ano} T{trimestre} no servidor.")
    return candidatos[-1]


def codigo_uf(texto):
    """Aceita a sigla (BA), o código do IBGE (29) ou BR."""
    valor = texto.strip().upper()
    siglas = {sigla: codigo for codigo, sigla in r.UF.items()}
    if valor == "BR" or valor in r.UF:
        return valor
    if valor in siglas:
        return siglas[valor]
    raise argparse.ArgumentTypeError(f"UF inválida: {texto}. Use a sigla (ex.: BA), o código ou BR.")


def baixar(ano, trimestre, pasta):
    with ftplib.FTP(FTP_HOST, timeout=120) as ftp:
        ftp.login()
        ftp.cwd(FTP_PATH.format(ano=ano))
        nome = escolher_arquivo(ftp.nlst(), ano, trimestre)
        destino = Path(pasta) / nome
        print(f"Baixando {nome}...")
        with open(destino, "wb") as arquivo:
            ftp.retrbinary(f"RETR {nome}", arquivo.write)
    return destino


def zip_para_parquet(caminho_zip, destino, ufs):
    """O DuckDB recorta as colunas de largura fixa direto do TXT. Retorna o nº de linhas."""
    with tempfile.TemporaryDirectory() as pasta:
        txt = Path(pasta) / "dados.txt"
        with zipfile.ZipFile(caminho_zip) as z:
            nome = next(n for n in z.namelist() if n.lower().endswith(".txt"))
            with z.open(nome) as origem, open(txt, "wb") as saida:
                shutil.copyfileobj(origem, saida)
        colunas = ", ".join(f'nullif(trim(substr(linha, {i}, {t})), \'\') AS "{n}"'
                            for n, i, t in LAYOUT)
        filtro = f"substr(linha, 6, 2) IN ({', '.join(map(literal, ufs))})" if ufs else "TRUE"
        parcial = destino.with_suffix(".parcial")
        con = duckdb.connect()
        total = con.execute(f"""
            COPY (
                SELECT {colunas}
                FROM read_csv({literal(txt)}, header=false, auto_detect=false, delim='\\t',
                              quote='', escape='', columns={{'linha': 'VARCHAR'}})
                WHERE {filtro}
            ) TO {literal(parcial)} (FORMAT parquet, COMPRESSION zstd)
        """).fetchone()[0]
        con.close()
    if not total:
        parcial.unlink()
        raise ValueError("Nenhum registro para as UFs pedidas.")
    parcial.replace(destino)  # só aparece com o nome final se terminou inteiro
    return total


def ufs_do_parquet(caminho):
    consulta = f"SELECT DISTINCT UF FROM read_parquet({literal(caminho)})"
    return {uf for (uf,) in duckdb.connect().execute(consulta).fetchall()}


def extrair(anos, trimestres, ufs=("29",), pasta=None, refazer=False, destino_banco=None):
    """`ufs` vazio = Brasil. Trimestres já baixados são aproveitados. Retorna as falhas.

    O banco só é (re)gerado quando não há falha; um banco anterior é preservado.
    """
    pasta = Path(pasta or r.PASTA_PARQUET)
    pasta.mkdir(parents=True, exist_ok=True)
    desejadas = set(ufs) or set(r.UF)
    falhas, prontos = [], []
    for ano in anos:
        for tri in trimestres:
            destino = pasta / f"pnad_{ano}T{tri}.parquet"
            if destino.exists() and not refazer and ufs_do_parquet(destino) == desejadas:
                print(f"{ano} T{tri}: já existe, pulando.")
                prontos.append(destino)
                continue
            try:
                with tempfile.TemporaryDirectory() as temporaria:
                    total = zip_para_parquet(baixar(ano, tri, temporaria), destino, ufs)
                print(f"{ano} T{tri}: {total} registros.")
                prontos.append(destino)
            except (*ftplib.all_errors, zipfile.BadZipFile, ValueError, StopIteration,
                    duckdb.Error) as erro:
                print(f"{ano} T{tri} falhou: {erro}")
                falhas.append(f"{ano} T{tri}")
    if prontos and not falhas:
        print("Gerando o banco DuckDB...")
        construir(prontos, destino_banco)  # só os períodos pedidos entram no banco
    return falhas


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pnad extrair", description=__doc__)
    parser.add_argument("--anos", type=int, nargs="+", default=ANOS_PADRAO)
    parser.add_argument("--trimestres", type=int, nargs="+", default=[1, 2, 3, 4],
                        choices=[1, 2, 3, 4])
    parser.add_argument("--uf", nargs="+", default=["29"], type=codigo_uf,
                        help="siglas (BA SP) ou códigos (29 35) das UFs, ou BR para o país inteiro")
    parser.add_argument("--refazer", action="store_true", help="baixa de novo o que já existe")
    args = parser.parse_args(argv)

    ufs = [] if "BR" in args.uf else args.uf
    falhas = extrair(args.anos, args.trimestres, ufs, refazer=args.refazer)
    if falhas:
        raise SystemExit(f"Extração incompleta, banco NÃO gerado. Falharam: {', '.join(falhas)}. "
                         "Rode de novo: os trimestres prontos são mantidos.")
    print(f"Banco pronto: {r.BANCO}")
