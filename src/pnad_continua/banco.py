"""Camada DuckDB: lê Parquet ou CSV, monta a tabela `base` e responde às consultas."""
from pathlib import Path

import duckdb
import pandas as pd

from pnad_continua import rotulos as r
from pnad_continua.cnae import CNAE_MACRO, CNAE_MICRO


def literal(texto):
    """Texto seguro para usar entre aspas em SQL."""
    return "'" + str(texto).replace("'", "''") + "'"


def _referencia(con, nome, dados):
    con.register("_tmp", pd.DataFrame({"codigo": list(dados), "rotulo": list(dados.values())}))
    con.execute(f"CREATE TABLE {nome} AS SELECT * FROM _tmp")
    con.unregister("_tmp")


class BancoIndisponivel(RuntimeError):
    """O banco ainda não foi gerado por uma extração completa."""


def abrir(caminho=None):
    """Abre, somente para leitura, um banco que já esteja pronto."""
    caminho = Path(caminho or r.BANCO)
    aviso = f"Banco não encontrado ou inválido: {caminho}. Rode a extração completa: pnad extrair"
    if not caminho.is_file():
        raise BancoIndisponivel(aviso)
    con = duckdb.connect()
    try:
        con.execute(f"ATTACH {literal(caminho)} AS pnad (READ_ONLY)")
        con.execute("USE pnad")
        con.execute("SELECT renda_principal FROM base, extracao LIMIT 1").fetchall()
    except duckdb.Error as erro:
        con.close()
        raise BancoIndisponivel(f"{aviso} ({erro})") from erro
    return con


def novo_cursor(con):
    """Cursor independente; ele não herda o banco selecionado pela conexão."""
    cursor = con.cursor()
    cursor.execute("USE pnad")
    return cursor


def construir(arquivos, destino=None):
    """Gera o banco a partir dos Parquet. Só substitui o anterior se terminar sem erro."""
    destino = Path(destino or r.BANCO)
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + ".parcial")
    parcial.unlink(missing_ok=True)
    con = duckdb.connect(str(parcial))
    try:
        _montar(con, arquivos)
        con.close()
        parcial.replace(destino)
    finally:
        con.close()
        parcial.unlink(missing_ok=True)


def _montar(con, arquivos):
    lista = ", ".join(literal(a) for a in arquivos)
    leitura = f"read_parquet([{lista}], union_by_name=true)"
    existentes = {linha[0] for linha in con.execute(f"DESCRIBE SELECT * FROM {leitura}").fetchall()}
    faltam = [c for c in r.COLUNAS if c not in existentes]
    if faltam:
        raise ValueError(f"Colunas ausentes nos dados: {faltam}")

    for nome, dados in [("uf", r.UF), ("sexo", r.SEXO), ("raca", r.RACA), ("instrucao", r.INSTRUCAO),
                        ("divisao", CNAE_MACRO), ("classe", CNAE_MICRO), ("sm", r.SALARIO_MINIMO)]:
        _referencia(con, f"ref_{nome}", dados)

    renda = " + ".join(f"COALESCE(TRY_CAST(d.{c} AS DOUBLE), 0)" for c in r.COLUNAS_RENDA)
    principal = " + ".join(f"COALESCE(TRY_CAST(d.{c} AS DOUBLE), 0)" for c in r.COLUNAS_RENDA[:2])
    con.execute(f"""
        CREATE TABLE base AS
        WITH dados AS (
            SELECT {", ".join(r.COLUNAS)} FROM {leitura}
        ), tipado AS (
            SELECT CAST(d.Ano AS INTEGER) AS Ano,
                   CAST(d.Trimestre AS INTEGER) AS Trimestre,
                   CAST(d.UF AS VARCHAR) AS uf_codigo,
                   d.Capital IS NOT NULL AS na_capital,
                   TRY_CAST(d.V1028 AS DOUBLE) AS peso,
                   TRY_CAST(d.V2007 AS INTEGER) AS sexo_codigo,
                   TRY_CAST(d.V2009 AS INTEGER) AS idade,
                   TRY_CAST(d.V2010 AS INTEGER) AS raca_codigo,
                   TRY_CAST(d.V3009A AS INTEGER) AS instrucao_codigo,
                   lpad(CAST(d.V4013 AS VARCHAR), 5, '0') AS cnae,
                   TRY_CAST(d.V4039 AS INTEGER) AS horas,
                   TRY_CAST(d.V4039C AS INTEGER) AS horas_efetivas,
                   {renda} AS renda,
                   {principal} AS renda_principal
            FROM dados d
        )
        SELECT t.*,
               t.Ano || ' T' || t.Trimestre AS Periodo,
               CASE WHEN renda_principal > 0 AND horas_efetivas > 0
                    THEN renda_principal / (horas_efetivas * 30 / 7) END AS renda_hora,
               CASE WHEN t.idade IS NULL OR t.idade < 14 THEN NULL
                    WHEN t.idade < 20 THEN '14 a 19'
                    WHEN t.idade >= 60 THEN '60 ou mais'
                    ELSE (t.idade // 10 * 10) || ' a ' || (t.idade // 10 * 10 + 9) END AS Faixa_Etaria,
               CASE WHEN t.cnae IS NULL THEN NULL
                    WHEN substr(t.cnae, 1, 2) = '86' THEN 'Saúde humana'
                    ELSE 'Demais setores' END AS Saude,
               COALESCE(u.rotulo, t.uf_codigo) AS UF,
               CASE WHEN na_capital THEN 'Capital' ELSE 'Fora da capital' END AS Localizacao,
               COALESCE(s.rotulo, {literal(r.NAO_INFORMADO)}) AS Sexo,
               COALESCE(c.rotulo, {literal(r.NAO_INFORMADO)}) AS Raca,
               COALESCE(i.rotulo, {literal(r.SEM_INSTRUCAO)}) AS Instrucao,
               dv.rotulo AS Setor,
               cl.rotulo AS Atividade,
               CASE WHEN t.Ano = 2023 AND t.Trimestre = 1 THEN 1302 ELSE m.rotulo END AS salario_minimo
        FROM tipado t
        LEFT JOIN ref_uf u ON u.codigo = t.uf_codigo
        LEFT JOIN ref_sexo s ON s.codigo = t.sexo_codigo
        LEFT JOIN ref_raca c ON c.codigo = t.raca_codigo
        LEFT JOIN ref_instrucao i ON i.codigo = t.instrucao_codigo
        LEFT JOIN ref_divisao dv ON dv.codigo = substr(t.cnae, 1, 2)
        LEFT JOIN ref_classe cl ON cl.codigo = t.cnae
        LEFT JOIN ref_sm m ON m.codigo = t.Ano
    """)
    sem_sm = con.execute("SELECT DISTINCT Ano FROM base WHERE salario_minimo IS NULL").fetchall()
    if sem_sm:
        raise ValueError(f"Inclua em SALARIO_MINIMO o(s) ano(s): {[a for (a,) in sem_sm]}")
    escopos = con.execute("""SELECT COUNT(DISTINCT ufs) FROM (
        SELECT string_agg(DISTINCT uf_codigo, ',' ORDER BY uf_codigo) AS ufs
        FROM base GROUP BY Periodo)""").fetchone()[0]
    if escopos > 1:
        raise ValueError("Os trimestres têm UFs diferentes entre si. Extraia todos com o mesmo --uf.")
    con.execute("CREATE VIEW recorte AS SELECT * FROM base")
    con.execute("""CREATE TABLE extracao AS
                   SELECT Periodo, COUNT(*) AS registros FROM base GROUP BY ALL ORDER BY ALL""")
    for tabela in [t for (t,) in con.execute("SHOW TABLES").fetchall() if t.startswith("ref_")]:
        con.execute(f"DROP TABLE {tabela}")


def filtrar(con, filtros, idade=None):
    """Retorna um cursor próprio em que `recorte` contém só as linhas filtradas."""
    cursor = novo_cursor(con)
    condicoes = ["TRUE"]
    for coluna, escolhidos in filtros.items():
        lista = ", ".join(literal(v) for v in escolhidos)
        condicoes.append(f"{coluna} IN ({lista})" if escolhidos else "FALSE")
    if idade:
        condicoes.append(f"idade BETWEEN {int(idade[0])} AND {int(idade[1])}")
    # view: não copia os dados a cada mudança de filtro
    cursor.execute(f"CREATE OR REPLACE TEMP VIEW recorte AS SELECT * FROM base "
                   f"WHERE {' AND '.join(condicoes)}")
    return cursor


def estatisticas(con, coluna, grupos=(), onde="TRUE", minimo=1):
    """Média, desvio e quartis ponderados. Quantil: 1º valor cujo peso acumulado alcança q.

    Primeiro soma os pesos por valor distinto; as janelas rodam sobre essa tabela
    pequena, e não sobre milhões de linhas.
    """
    chaves = "".join(f"{g}, " for g in grupos)
    particao = f"PARTITION BY {', '.join(grupos)}" if grupos else ""
    agrupar = f"GROUP BY {', '.join(grupos)} HAVING SUM(n) >= {int(minimo)}" if grupos else ""
    validos = " AND ".join([f"{coluna} IS NOT NULL", "peso IS NOT NULL", onde,
                            *(f"{g} IS NOT NULL" for g in grupos)])
    return con.execute(f"""
        WITH v AS (
            SELECT {chaves} {coluna} AS x, SUM(peso) AS p, COUNT(*) AS n
            FROM recorte WHERE {validos}
            GROUP BY {chaves} x
        ), a AS (
            SELECT *,
                   SUM(p) OVER ({particao} ORDER BY x) AS acumulado,
                   SUM(p) OVER ({particao}) AS total,
                   SUM(p * x) OVER ({particao}) / SUM(p) OVER ({particao}) AS media
            FROM v
        )
        SELECT {chaves}
               COALESCE(SUM(n), 0)::BIGINT AS "Registros",
               SUM(x * p) / SUM(p) AS "Média",
               MIN(x) FILTER (WHERE acumulado >= 0.5 * total) AS "Mediana",
               sqrt(SUM(p * pow(x - media, 2)) / SUM(p)) AS "Desvio-padrão",
               MIN(x) FILTER (WHERE acumulado >= 0.25 * total) AS "Q1",
               MIN(x) FILTER (WHERE acumulado >= 0.75 * total) AS "Q3"
        FROM a {agrupar}
        {"ORDER BY " + ", ".join(grupos) if grupos else ""}
    """).df()


def populacao(con, grupo, onde="TRUE"):
    """Pessoas estimadas por categoria, na média dos trimestres do recorte."""
    return con.execute(f"""
        SELECT {grupo} AS grupo,
               SUM(peso) / (SELECT COUNT(DISTINCT Periodo) FROM recorte) AS "Pessoas"
        FROM recorte
        WHERE {grupo} IS NOT NULL AND peso IS NOT NULL AND {onde}
        GROUP BY ALL ORDER BY ALL
    """).df().set_index("grupo")
