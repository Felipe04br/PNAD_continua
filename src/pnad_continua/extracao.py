"""Baixa os microdados trimestrais da PNAD Contínua e gera o Banco_de_dados.csv."""
import argparse
import ftplib
import io
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

from pnad_continua.cnae import CNAE_MACRO, CNAE_MICRO
from pnad_continua.estatisticas import CSV_PADRAO
from pnad_continua.layout import LAYOUT

FTP_HOST = "ftp.ibge.gov.br"
FTP_PATH = ("/Trabalho_e_Rendimento/Pesquisa_Nacional_por_Amostra_de_Domicilios_continua/"
            "Trimestral/Microdados/{ano}/")
ANOS_PADRAO = [2023, 2024, 2025]
UFS = {"RO": "11", "AC": "12", "AM": "13", "RR": "14", "PA": "15", "AP": "16", "TO": "17",
       "MA": "21", "PI": "22", "CE": "23", "RN": "24", "PB": "25", "PE": "26", "AL": "27",
       "SE": "28", "BA": "29", "MG": "31", "ES": "32", "RJ": "33", "SP": "35", "PR": "41",
       "SC": "42", "RS": "43", "MS": "50", "MT": "51", "GO": "52", "DF": "53"}


def escolher_arquivo(arquivos, ano, trimestre):
    """Localiza o zip pelo nome (PNADC_TTAAAA...), e não pela posição na lista."""
    prefixo = f"PNADC_{trimestre:02d}{ano}"
    candidatos = sorted(a for a in arquivos if a.startswith(prefixo) and a.endswith(".zip"))
    if not candidatos:
        raise FileNotFoundError(f"Não há arquivo para {ano} T{trimestre} no servidor.")
    return candidatos[-1]  # a revisão mais recente


def codigo_uf(texto):
    """Aceita a sigla (BA) ou o código do IBGE (29)."""
    valor = texto.strip().upper()
    if valor in UFS.values():
        return valor
    if valor in UFS:
        return UFS[valor]
    raise argparse.ArgumentTypeError(f"UF inválida: {texto}. Use a sigla (ex.: BA) ou o código.")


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


def ler_zip(caminho_zip, uf):
    """Filtra a UF lendo direto de dentro do zip, sem extrair o TXT do Brasil."""
    codigo = uf.encode()
    with zipfile.ZipFile(caminho_zip) as z:
        nome_txt = next(n for n in z.namelist() if n.lower().endswith(".txt"))
        with z.open(nome_txt) as txt:
            linhas = b"".join(linha for linha in txt if linha[5:7] == codigo)
    if not linhas:
        raise ValueError(f"Nenhum registro da UF {uf} em {caminho_zip.name}.")
    return pd.read_fwf(
        io.BytesIO(linhas),
        colspecs=[(inicio - 1, inicio - 1 + tamanho) for _, inicio, tamanho in LAYOUT],
        names=[nome for nome, _, _ in LAYOUT],
        dtype=str,
        encoding="latin-1",
    )


def classificar(df):
    df["CNAE_MACRO"] = df["V4013"].str[:2].map(CNAE_MACRO).fillna("Não classificado")
    df["CNAE_MICRO"] = df["V4013"].map(CNAE_MICRO).fillna("Não classificado")
    return df


def extrair(anos, trimestres, uf="29"):
    """Retorna (DataFrame, lista de períodos que falharam)."""
    partes, falhas = [], []
    for ano in anos:
        for tri in trimestres:
            print(f"\n--- {ano} T{tri} ---")
            try:
                with tempfile.TemporaryDirectory() as pasta:  # apagada ao sair
                    parte = ler_zip(baixar(ano, tri, pasta), uf)
                print(f"{len(parte)} registros da UF {uf}.")
                partes.append(parte)
            except (*ftplib.all_errors, zipfile.BadZipFile, ValueError, StopIteration) as erro:
                print(f"Falhou: {erro}")
                falhas.append(f"{ano} T{tri}")
    df = classificar(pd.concat(partes, ignore_index=True)) if partes else None
    return df, falhas


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pnad extrair", description=__doc__)
    parser.add_argument("--anos", type=int, nargs="+", default=ANOS_PADRAO)
    parser.add_argument("--trimestres", type=int, nargs="+", default=[1, 2, 3, 4],
                        choices=[1, 2, 3, 4])
    parser.add_argument("--uf", default="29", type=codigo_uf,
                        help="sigla (BA) ou código (29) de uma UF")
    parser.add_argument("--saida", type=Path, default=CSV_PADRAO)
    parser.add_argument("--permitir-incompleto", action="store_true",
                        help="grava o CSV mesmo se algum trimestre falhar")
    args = parser.parse_args(argv)

    df, falhas = extrair(args.anos, args.trimestres, args.uf)
    if df is None:
        raise SystemExit("Nenhum trimestre foi processado.")
    if falhas and not args.permitir_incompleto:
        raise SystemExit(f"CSV NÃO gravado. Falharam: {', '.join(falhas)}. "
                         "Tente de novo ou use --permitir-incompleto.")
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.saida, index=False, encoding="utf-8")
    print(f"\n{args.saida}: {len(df)} linhas e {df.shape[1]} colunas.")
