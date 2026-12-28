"""Caminhos, colunas usadas e tabelas de referência que traduzem os códigos."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA_PARQUET = RAIZ / "data" / "parquet"
BANCO = RAIZ / "data" / "pnad.duckdb"

COLUNAS_RENDA = ["V403412", "V403422", "V405112", "V405122", "V405912", "V405922"]
COLUNAS = ["Ano", "Trimestre", "UF", "Capital", "V1028", "V2007", "V2009", "V2010", "V3009A",
           "V4013", "V4039", "V4039C", *COLUNAS_RENDA]

UF = {"11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
      "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
      "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
      "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF"}
SEXO = {1: "Homem", 2: "Mulher"}
RACA = {1: "Branca", 2: "Preta", 3: "Amarela", 4: "Parda", 5: "Indígena", 9: "Ignorado"}
INSTRUCAO = {
    1: "Creche", 2: "Pré-escola", 3: "Classe de alfabetização",
    4: "Alfabetização de jovens e adultos", 5: "Antigo primário", 6: "Antigo ginasial",
    7: "Fundamental regular", 8: "EJA do fundamental", 9: "Antigo científico/clássico",
    10: "Médio regular", 11: "EJA do médio", 12: "Superior (graduação)", 13: "Especialização",
    14: "Mestrado", 15: "Doutorado",
}
SEM_INSTRUCAO = "Não se aplica (inclui quem estuda)"
NAO_INFORMADO = "Não informado"

# Valor vigente na maior parte de cada ano (o 1º trimestre de 2023 é tratado em banco.py)
SALARIO_MINIMO = {2012: 622, 2013: 678, 2014: 724, 2015: 788, 2016: 880, 2017: 937,
                  2018: 954, 2019: 998, 2020: 1045, 2021: 1100, 2022: 1212,
                  2023: 1320, 2024: 1412, 2025: 1518, 2026: 1621}
FAIXAS = ["Sem rendimento do trabalho", "Até 1 SM", "1 a 2 SM", "2 a 3 SM",
          "3 a 5 SM", "5 a 10 SM", "Mais de 10 SM"]
