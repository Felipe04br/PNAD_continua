"""Frases de leitura das análises, calculadas a partir das próprias tabelas."""


def _n(valor, casas=0):
    return f"{valor:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def _extremos(indicador, rotulo):
    """Maior e menor valor entre os grupos, se houver ao menos dois."""
    serie = indicador.tabela[indicador.coluna].dropna()
    medida = indicador.coluna.lower()
    if len(serie) < 2 or serie.min() <= 0:
        return None
    maior, menor = serie.max(), serie.min()
    return (f"{rotulo}: maior {medida} em **{serie.idxmax()}** (R$ {_n(maior, 2)}) e menor em "
            f"**{serie.idxmin()}** (R$ {_n(menor, 2)}), razão de {_n(maior / menor, 1)} vez(es).")


def gerar(indicadores):
    """Retorna {nome da aba: [frases]} apenas com o que os dados permitem afirmar."""
    i = {x.chave: x for x in indicadores}
    frases = {aba: [] for aba in ("Renda", "Escolaridade", "Demografia", "Setores (CNAE)",
                                  "Desigualdade")}

    def juntar(aba, frase):
        if frase:
            frases[aba].append(frase)

    for aba, chave, rotulo in [("Renda", "hora_sexo", "Por hora trabalhada"),
                               ("Escolaridade", "mediana_instrucao", "Renda mensal por curso"),
                               ("Escolaridade", "hora_instrucao", "Renda por hora por curso"),
                               ("Demografia", "renda_idade", "Por faixa etária"),
                               ("Setores (CNAE)", "setores_renda", "Entre os setores"),
                               ("Setores (CNAE)", "saude_comparacao", "Saúde x demais"),
                               ("Desigualdade", "media_raca", "Por cor ou raça")]:
        if chave in i:
            juntar(aba, _extremos(i[chave], rotulo))

    if "mulheres_setor" in i:
        serie = i["mulheres_setor"].tabela["Percentual"]
        juntar("Setores (CNAE)", f"Participação feminina: de {_n(serie.min(), 1)}% (**{serie.idxmin()}**) "
                                 f"a {_n(serie.max(), 1)}% (**{serie.idxmax()}**).")
    if "razao_sexo_instrucao" in i:
        serie = i["razao_sexo_instrucao"].tabela["Percentual"]
        juntar("Desigualdade", f"Comparando o mesmo curso, a mediana das mulheres vai de "
                               f"{_n(serie.min())}% a {_n(serie.max())}% da dos homens.")
    if "decimos_renda" in i:
        fatia = i["decimos_renda"].tabela["Percentual"]
        topo, base = fatia.get("10º", 0), sum(fatia.get(f"{d}º", 0) for d in range(1, 5))
        juntar("Desigualdade", f"Os 10% com maior renda somam **{_n(topo, 1)}%** do total; "
                               f"os 40% com menor renda somam **{_n(base, 1)}%**.")
    if "evolucao_sexo" in i:
        t = i["evolucao_sexo"].tabela
        for sexo in t.columns:
            serie = t[sexo].dropna()
            if len(serie) >= 2:
                variacao = 100 * (serie.iloc[-1] / serie.iloc[0] - 1)
                juntar("Renda", f"{sexo}: a mediana variou {_n(variacao, 1)}% de {serie.index[0]} "
                                f"a {serie.index[-1]} (nominal).")
    if "lorenz" in i:
        juntar("Desigualdade", i["lorenz"].base.split("; ")[1].capitalize()
               + " (0 = igualdade; 1 = concentração total).")
    return frases
