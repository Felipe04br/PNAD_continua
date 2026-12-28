"""Fonte única das tabelas (calculadas em SQL) de gráficos, análise, Excel e dashboard."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pnad_continua import banco
from pnad_continua import rotulos as r

RENDA = "renda > 0"
# Saúde humana (CNAE 86) e o comércio que reúne produtos farmacêuticos, médicos e cosméticos
SAUDE = "(substr(cnae, 1, 2) = '86' OR cnae = '48071')"
FAIXA = """CASE WHEN idade IS NULL OR idade < 14 THEN NULL
                WHEN renda <= 0 THEN 'Sem rendimento do trabalho'
                WHEN renda <= salario_minimo THEN 'Até 1 SM'
                WHEN renda <= 2 * salario_minimo THEN '1 a 2 SM'
                WHEN renda <= 3 * salario_minimo THEN '2 a 3 SM'
                WHEN renda <= 5 * salario_minimo THEN '3 a 5 SM'
                WHEN renda <= 10 * salario_minimo THEN '5 a 10 SM'
                ELSE 'Mais de 10 SM' END"""
INSTRUCOES = [*r.INSTRUCAO.values(), r.SEM_INSTRUCAO]
RACAS = [*r.RACA.values(), r.NAO_INFORMADO]


@dataclass(frozen=True)
class Indicador:
    chave: str  # nome do PNG e da aba do Excel (máximo de 31 caracteres)
    titulo: str
    base: str  # quem entra na conta
    tabela: pd.DataFrame
    coluna: str  # coluna da tabela que vai para o gráfico
    horizontal: bool = False
    maiores: int | None = None  # o gráfico mostra só os N maiores; a tabela mostra todos
    unidade: str = "pessoas"  # "reais", "pessoas" ou "percentual"
    # "barra", "linha", "empilhada", "piramide", "dispersao", "calor" ou "lorenz"
    tipo: str = "barra"

    @property
    def eixo(self) -> str:
        return {"reais": "R$", "pessoas": "Pessoas (estimativa)", "percentual": "%"}[self.unidade]

    @property
    def serie(self) -> pd.Series:
        serie = self.tabela[self.coluna]
        return serie if self.maiores is None else serie.sort_values().tail(self.maiores)


def resumo(con):
    """Estatísticas das variáveis numéricas."""
    partes = []
    for nome, coluna, onde in [("Idade", "idade", "TRUE"), ("Horas habituais", "horas", "TRUE"),
                               ("Horas efetivas", "horas_efetivas", "TRUE"),
                               ("Renda do trabalho (> 0)", "renda", RENDA)]:
        linha = banco.estatisticas(con, coluna, onde=onde)
        linha.index = [nome]
        partes.append(linha)
    return pd.concat(partes).rename_axis("Variável")


def _ordenar(tabela, ordem):
    if ordem is None:
        return tabela
    return tabela.reindex([i for i in ordem if i in tabela.index]).rename_axis(tabela.index.name)


def _renda(con, grupo, ordem=None, onde=RENDA, coluna="renda"):
    tabela = banco.estatisticas(con, coluna, (grupo,), onde, minimo=30).set_index(grupo)
    return _ordenar(tabela[["Registros", "Média", "Mediana"]], ordem)


def _pessoas(con, grupo, onde="TRUE", ordem=None, nome=None):
    tabela = banco.populacao(con, grupo, onde).rename_axis(nome or grupo)
    tabela["Percentual"] = 100 * tabela["Pessoas"] / tabela["Pessoas"].sum()
    return _ordenar(tabela, ordem)


def _medianas_cruzadas(con, linhas):
    """Renda mediana por (categoria, sexo); células com menos de 30 registros ficam vazias."""
    dados = banco.estatisticas(con, "renda", (linhas, "Sexo"), RENDA, minimo=30)
    tabela = dados.pivot(index=linhas, columns="Sexo", values="Mediana").sort_index()
    tabela.columns.name = None
    return tabela[sorted(tabela.columns)]


def _percentual_mulheres(con):
    return con.execute("""
        SELECT Setor, COUNT(*) AS "Registros",
               100 * COALESCE(SUM(peso) FILTER (WHERE Sexo = 'Mulher'), 0) / SUM(peso) AS "Percentual"
        FROM recorte WHERE Setor IS NOT NULL AND peso IS NOT NULL
        GROUP BY Setor HAVING COUNT(*) >= 30 ORDER BY "Percentual", Setor
    """).df().set_index("Setor")


def _razao_mulher_homem(con):
    tabela = _medianas_cruzadas(con, "Instrucao").reindex(columns=["Homem", "Mulher"]).dropna()
    tabela["Percentual"] = 100 * tabela["Mulher"] / tabela["Homem"]
    return _ordenar(tabela.rename_axis("Instrucao"), INSTRUCOES)


def decimos_de_renda(con):
    """Fatia da soma das rendas que fica com cada décimo (ponderado)."""
    dados = con.execute("""
        WITH a AS (
            SELECT renda, peso,
                   (SUM(peso) OVER (ORDER BY renda, peso ROWS UNBOUNDED PRECEDING) - peso / 2)
                   / SUM(peso) OVER () AS posicao,
                   COUNT(*) OVER () AS n
            FROM recorte WHERE renda > 0 AND peso IS NOT NULL
        )
        SELECT LEAST(FLOOR(posicao * 10), 9)::INTEGER + 1 AS decimo, SUM(renda * peso) AS massa
        FROM a WHERE n >= 30 GROUP BY decimo ORDER BY decimo
    """).df()
    tabela = pd.DataFrame({"Percentual": 100 * dados["massa"] / dados["massa"].sum()})
    tabela.index = [f"{d}º" for d in dados["decimo"]]
    return tabela.rename_axis("Décimo")


def lorenz(con):
    """Curva de Lorenz (a cada 5% da população) e índice de Gini."""
    dados = con.execute("""
        SELECT renda, SUM(peso) AS peso, COUNT(*) AS n
        FROM recorte WHERE renda > 0 AND peso IS NOT NULL GROUP BY renda ORDER BY renda
    """).df()
    if dados["n"].sum() < 30:
        return pd.DataFrame(columns=["Renda acumulada"]), float("nan")
    pop = np.concatenate([[0], dados["peso"].cumsum() / dados["peso"].sum()])
    massa = (dados["renda"] * dados["peso"]).cumsum()
    renda = np.concatenate([[0], massa / massa.iloc[-1]])
    gini = 1 - float(np.sum(np.diff(pop) * (renda[1:] + renda[:-1])))
    pontos = np.arange(0, 101, 5)
    tabela = pd.DataFrame({"Renda acumulada": 100 * np.interp(pontos / 100, pop, renda)},
                          index=pd.Index(pontos, name="% da população"))
    return tabela, gini


def _faixas_por_curso(con):
    dados = con.execute(f"""
        SELECT Instrucao, {FAIXA} AS faixa, SUM(peso) AS peso, COUNT(*) AS n
        FROM recorte WHERE peso IS NOT NULL AND idade >= 14 GROUP BY ALL
    """).df()
    totais = dados.groupby("Instrucao")[["peso", "n"]].sum()
    validos = totais[totais["n"] >= 30]
    tabela = dados.pivot(index="Instrucao", columns="faixa", values="peso")
    tabela = tabela.reindex(index=validos.index, columns=r.FAIXAS).fillna(0)
    tabela = 100 * tabela.div(validos["peso"], axis=0)
    tabela.columns.name = None
    return _ordenar(tabela, INSTRUCOES)


def _piramide(con):
    dados = con.execute("""
        SELECT LEAST(idade // 5 * 5, 80) AS inicio, Sexo,
               SUM(peso) / (SELECT COUNT(DISTINCT Periodo) FROM recorte) AS pessoas
        FROM recorte WHERE idade IS NOT NULL AND peso IS NOT NULL AND Sexo IN ('Homem', 'Mulher')
        GROUP BY ALL ORDER BY ALL
    """).df()
    if dados.empty:
        return pd.DataFrame()
    tabela = dados.pivot(index="inicio", columns="Sexo", values="pessoas").fillna(0)
    tabela.index = [f"{i} a {i + 4}" if i < 80 else "80 ou mais" for i in tabela.index]
    tabela.columns.name = None
    return tabela.rename_axis("Idade")


def _setores_cruzados(con):
    return pd.concat({"Mulheres (%)": _percentual_mulheres(con)["Percentual"],
                      "Mediana": _renda(con, "Setor")["Mediana"],
                      "Pessoas": banco.populacao(con, "Setor")["Pessoas"]},
                     axis=1, join="inner").rename_axis("Setor")


def calcular(con):
    """Todos os indicadores com dados, na ordem de apresentação."""
    lista = []
    geral = "Todas as idades"
    base = "Quem tem renda do trabalho; grupos com 30 ou mais registros"
    celulas = "Quem tem renda do trabalho; células com 30 ou mais registros"
    nominal = base + "; valores nominais"
    base_hora = "Trabalho principal, com horas efetivas na semana; grupos com 30 ou mais registros"

    def add(chave, titulo, legenda, tabela, coluna, **opcoes):
        lista.append(Indicador(chave, titulo, legenda, tabela, coluna, **opcoes))

    def reais(chave, titulo, legenda, tabela, **opcoes):
        add(chave, titulo, legenda, tabela, "Mediana", unidade="reais", **opcoes)

    def pessoas(chave, titulo, legenda, grupo, onde="TRUE", ordem=None, nome=None, **opcoes):
        add(chave, titulo, legenda, _pessoas(con, grupo, onde, ordem, nome), "Pessoas", **opcoes)

    def percentual(chave, titulo, legenda, tabela, **opcoes):
        add(chave, titulo, legenda, tabela, "Percentual", unidade="percentual", **opcoes)

    pessoas("faixas_rendimento", "População por faixa de renda", "População de 14 anos ou mais",
            FAIXA, ordem=r.FAIXAS, nome="Faixa_Renda")
    reais("mediana_sexo", "Renda mediana por sexo", base, _renda(con, "Sexo"))
    add("media_raca", "Renda média por cor ou raça", base, _renda(con, "Raca", RACAS), "Média",
        unidade="reais", horizontal=True)
    reais("mediana_instrucao", "Renda mediana por curso mais elevado", base,
          _renda(con, "Instrucao", INSTRUCOES))
    reais("setores_renda", "Setores com maior renda mediana", base, _renda(con, "Setor"),
          horizontal=True, maiores=10)
    pessoas("idade", "Distribuição de idade (classes de 5 anos)", geral, "idade // 5 * 5",
            nome="Idade")
    pessoas("populacao_raca", "População por cor ou raça", geral, "Raca", ordem=RACAS)
    pessoas("populacao_instrucao", "Curso mais elevado frequentado", geral, "Instrucao",
            ordem=INSTRUCOES)
    pessoas("setores_ocupacao", "Setores com mais pessoas", "Quem informou atividade", "Setor",
            horizontal=True, maiores=20)
    pessoas("horas_habituais", "Horas habituais por semana (classes de 10 h)", "Quem informou horas",
            "horas // 10 * 10", nome="Horas")

    reais("hora_sexo", "Renda mediana por hora, por sexo", base_hora,
          _renda(con, "Sexo", onde="TRUE", coluna="renda_hora"))
    reais("hora_instrucao", "Renda mediana por hora, por curso", base_hora,
          _renda(con, "Instrucao", INSTRUCOES, "TRUE", "renda_hora"))
    reais("renda_idade", "Renda mediana por faixa etária", base, _renda(con, "Faixa_Etaria"))
    reais("saude_comparacao", "Saúde e demais setores: renda mediana", base, _renda(con, "Saude"))
    percentual("mulheres_setor", "Participação das mulheres em cada setor",
               "Quem informou atividade; setores com 30 ou mais registros",
               _percentual_mulheres(con), horizontal=True)
    percentual("razao_sexo_instrucao", "Renda das mulheres em % da dos homens, por curso",
               "Medianas; 100% = igualdade; 30 ou mais registros de cada sexo",
               _razao_mulher_homem(con))
    percentual("decimos_renda", "Fatia da renda total em cada décimo",
               "Quem tem renda do trabalho, do 1º (menor) ao 10º (maior)", decimos_de_renda(con))

    evolucao = _medianas_cruzadas(con, "Periodo")
    if len(evolucao) < 2:
        evolucao = evolucao.iloc[0:0]
    faixas, piramide = _faixas_por_curso(con), _piramide(con)
    raca = _medianas_cruzadas(con, "Raca")
    curva, gini = lorenz(con)

    def primeira(tabela):
        return tabela.columns[0] if len(tabela.columns) else "Homem"

    add("evolucao_sexo", "Evolução da renda mediana por sexo", celulas + "; valores nominais",
        evolucao, primeira(evolucao), unidade="reais", tipo="linha")
    add("faixas_por_curso", "Faixas de renda dentro de cada curso",
        "População de 14 anos ou mais; cursos com 30 ou mais registros", faixas, r.FAIXAS[0],
        unidade="percentual", tipo="empilhada")
    add("piramide_etaria", "Pirâmide etária", "Todas as idades; média por trimestre", piramide,
        primeira(piramide), tipo="piramide")
    add("setores_dispersao", "Setores: presença feminina e renda",
        "Setores com 30 ou mais registros; o tamanho do círculo indica pessoas",
        _setores_cruzados(con), "Mediana", unidade="reais", tipo="dispersao")
    add("calor_raca_sexo", "Renda mediana por cor ou raça e sexo", celulas, raca, primeira(raca),
        unidade="reais", tipo="calor")
    add("lorenz", "Curva de Lorenz",
        f"Quem tem renda do trabalho; índice de Gini = {gini:.3f}".replace(".", ","), curva,
        "Renda acumulada", unidade="percentual", tipo="lorenz")

    # Análises que dependem do volume de dados desta versão
    if con.execute("SELECT COUNT(DISTINCT Periodo) FROM recorte").fetchone()[0] > 1:
        add("evolucao_renda", "Evolução da renda do trabalho", nominal,
            _renda(con, "Periodo")[["Média", "Mediana"]], "Mediana", unidade="reais", tipo="linha")
        ocupados = con.execute("""SELECT Periodo, SUM(peso) AS "Pessoas" FROM recorte
                                  WHERE renda > 0 GROUP BY Periodo ORDER BY Periodo""").df()
        add("evolucao_pessoas_renda", "Pessoas com renda do trabalho", "Estimativa por trimestre",
            ocupados.set_index("Periodo"), "Pessoas", tipo="linha")
    if con.execute("SELECT COUNT(DISTINCT UF) FROM recorte").fetchone()[0] > 1:
        reais("renda_uf", "Renda mediana por UF", nominal, _renda(con, "UF"), horizontal=True)
    reais("renda_capital", "Renda mediana: capital e fora da capital", base,
          _renda(con, "Localizacao"))
    saude = base + "; CNAE 86 e 48071"
    reais("saude_renda", "Saúde: renda mediana por atividade", saude,
          _renda(con, "Atividade", onde=f"{RENDA} AND {SAUDE}"), horizontal=True)
    reais("saude_sexo", "Saúde: renda mediana por sexo", saude,
          _renda(con, "Sexo", onde=f"{RENDA} AND {SAUDE}"))
    pessoas("saude_pessoas", "Saúde: pessoas por atividade", "CNAE 86 e 48071", "Atividade",
            onde=SAUDE, horizontal=True)
    return [i for i in lista if not i.tabela.empty]
