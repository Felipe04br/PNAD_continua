"""Lê as tabelas da CNAE Domiciliar 2.0 guardadas em CSV."""
import csv
from importlib.resources import files


def _ler(nome):
    caminho = files("pnad_continua") / "referencia" / nome
    with caminho.open(encoding="utf-8", newline="") as arquivo:
        return {linha["codigo"]: linha["descricao"] for linha in csv.DictReader(arquivo)}


CNAE_MACRO = _ler("cnae_divisao.csv")
CNAE_MICRO = _ler("cnae_classe.csv")
