"""Dashboard Streamlit. Execute com: pnad dashboard"""
import pandas as pd
import streamlit as st

from pnad_continua import banco, destaques, graficos_interativos, indicadores, rotulos

ABAS = {
    "Renda": ["faixas_rendimento", "mediana_sexo", "hora_sexo", "evolucao_sexo"],
    "Escolaridade": ["faixas_por_curso", "mediana_instrucao", "hora_instrucao", "populacao_instrucao"],
    "Demografia": ["piramide_etaria", "renda_idade", "idade", "populacao_raca", "horas_habituais"],
    "Setores (CNAE)": ["setores_dispersao", "saude_comparacao", "mulheres_setor",
                       "setores_ocupacao", "setores_renda"],
    "Desigualdade": ["lorenz", "calor_raca_sexo", "decimos_renda", "razao_sexo_instrucao", "media_raca"],
    "Evolução": ["evolucao_renda", "evolucao_pessoas_renda"],
    "Saúde": ["saude_renda", "saude_sexo", "saude_pessoas"],
    "Território": ["renda_uf", "renda_capital"],
}


@st.cache_resource(max_entries=1, on_release=lambda con: con.close())
def abrir_banco(versao):  # "versao" reabre o banco quando o arquivo muda
    return banco.abrir()


def versao_do_banco():
    return rotulos.BANCO.stat().st_mtime_ns if rotulos.BANCO.exists() else 0


def reais(valor):
    if pd.isna(valor):
        return "—"
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def filtrar(con):
    st.sidebar.title("Filtros")
    cursor = banco.novo_cursor(con)
    filtros = {}
    for coluna, rotulo in [("Periodo", "Períodos"), ("UF", "UF"), ("Sexo", "Sexo"),
                           ("Raca", "Cor ou raça"), ("Instrucao", "Curso mais elevado")]:
        consulta = f"SELECT DISTINCT {coluna} FROM base ORDER BY 1"
        opcoes = [v for (v,) in cursor.execute(consulta).fetchall()]
        filtros[coluna] = st.sidebar.multiselect(rotulo, opcoes, default=opcoes)
    minima, maxima = cursor.execute("SELECT MIN(idade), MAX(idade) FROM base").fetchone()
    faixa = st.sidebar.slider("Faixa etária", minima, maxima, (minima, maxima))
    return banco.filtrar(con, filtros, faixa)


def mostrar_indicadores(con):
    pessoas, registros = con.execute(
        "SELECT SUM(peso) / COUNT(DISTINCT Periodo), COUNT(*) FROM recorte").fetchone()
    tabela = indicadores.resumo(con)
    colunas = st.columns(4)
    colunas[0].metric("Pessoas (estimativa)", f"{pessoas:,.0f}".replace(",", "."),
                      help=f"{registros} registros na amostra")
    colunas[1].metric("Renda média", reais(tabela.loc["Renda do trabalho (> 0)", "Média"]))
    colunas[2].metric("Renda mediana", reais(tabela.loc["Renda do trabalho (> 0)", "Mediana"]))
    colunas[3].metric("Idade média", f"{tabela.loc['Idade', 'Média']:.1f} anos")


def mostrar_graficos(con):
    disponiveis = {i.chave: i for i in indicadores.calcular(con)}
    frases = destaques.gerar(disponiveis.values())
    for aba, (nome, chaves) in zip(st.tabs(list(ABAS)), ABAS.items(), strict=True):
        with aba:
            if frases.get(nome):
                texto = "\n".join(f"- {frase}" for frase in frases[nome])
                st.info(texto.replace("$", "\\$"))  # "$" sozinho viraria fórmula
            for chave in chaves:
                if chave not in disponiveis:
                    st.caption(f"Sem dados suficientes para o gráfico “{chave}” com estes filtros.")
                    continue
                indicador = disponiveis[chave]
                st.plotly_chart(
                    graficos_interativos.figura(indicador),
                    key=f"grafico_{chave}",
                    config={"displaylogo": False, "toImageButtonOptions": {"filename": chave, "scale": 2}},
                )
                with st.expander("Ver tabela"):
                    st.dataframe(indicador.tabela.round(2))
                    st.download_button("📥 Baixar CSV", indicador.tabela.to_csv().encode("utf-8-sig"),
                                       f"{chave}.csv", "text/csv", key=f"csv_{chave}")


def mostrar_tabelas(con):
    st.subheader("Estatísticas descritivas")
    tabela = indicadores.resumo(con)
    st.dataframe(tabela.round(2))
    st.download_button("📥 Baixar CSV", tabela.to_csv().encode("utf-8-sig"),
                       "estatisticas_globais.csv", "text/csv", key="csv_resumo")


def main():
    st.set_page_config(page_title="Dashboard PNAD", page_icon="📊", layout="wide")
    st.title("📊 Perfil Socioeconômico — PNAD Contínua")
    try:
        con = abrir_banco(versao_do_banco())
    except banco.BancoIndisponivel as erro:
        st.error(str(erro))
        st.stop()

    recorte = filtrar(con)
    if not recorte.execute("SELECT COUNT(*) FROM recorte").fetchone()[0]:
        st.warning("Nenhum dado para os filtros selecionados.")
        st.stop()

    mostrar_indicadores(recorte)
    mostrar_graficos(recorte)
    mostrar_tabelas(recorte)
    st.caption(
        "Estimativas ponderadas por V1028. Renda = rendimento efetivo de todos os trabalhos, "
        "em valores nominais (sem deflação). Grupos com menos de 30 registros são omitidos das "
        "comparações de renda."
    )


main()
