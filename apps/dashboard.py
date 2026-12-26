"""Dashboard Streamlit. Execute com: pnad dashboard"""
import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from pnad_continua import estatisticas as pnad
from pnad_continua import graficos

ABAS = {
    "Renda": ["faixas_rendimento", "mediana_sexo"],
    "Escolaridade": ["mediana_instrucao", "populacao_instrucao"],
    "Demografia": ["idade", "populacao_raca", "horas_habituais"],
    "Setores (CNAE)": ["setores_ocupacao", "setores_renda"],
    "Desigualdade": ["mediana_raca"],
}


@st.cache_data
def carregar_dados(versao):  # "versao" invalida o cache quando o CSV muda
    return pnad.carregar()


def reais(valor):
    if pd.isna(valor):
        return "—"
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def filtrar(df):
    st.sidebar.title("Filtros")
    filtros = {}
    for coluna, rotulo in [("Periodo", "Períodos"), ("Sexo", "Sexo"),
                           ("Raca", "Cor ou raça"), ("Instrucao", "Curso mais elevado")]:
        opcoes = sorted(df[coluna].unique())
        filtros[coluna] = st.sidebar.multiselect(rotulo, opcoes, default=opcoes)
    minima, maxima = int(df["V2009"].min()), int(df["V2009"].max())
    de, ate = st.sidebar.slider("Faixa etária", minima, maxima, (minima, maxima))

    mascara = df["V2009"].between(de, ate)
    for coluna, escolhidos in filtros.items():
        mascara &= df[coluna].isin(escolhidos)
    return df[mascara]


def mostrar_indicadores(df):
    renda = pnad.estatisticas(pnad.com_renda(df), "Renda")
    pessoas = df[pnad.PESO].sum() / df["Periodo"].nunique()
    colunas = st.columns(4)
    colunas[0].metric("Pessoas (estimativa)", f"{pessoas:,.0f}".replace(",", "."),
                      help=f"{len(df)} registros na amostra")
    colunas[1].metric("Renda média", reais(renda["Média"]))
    colunas[2].metric("Renda mediana", reais(renda["Mediana"]))
    colunas[3].metric("Idade média", f"{pnad.estatisticas(df, 'V2009')['Média']:.1f} anos")


def mostrar_graficos(df):
    figuras = dict(graficos.todos(df))
    for aba, nomes in zip(st.tabs(list(ABAS)), ABAS.values(), strict=True):
        with aba:
            for nome in nomes:
                if nome not in figuras:
                    st.info(f"Dados insuficientes para o gráfico “{nome}”.")
                    continue
                st.pyplot(figuras[nome])
                imagem = io.BytesIO()
                figuras[nome].savefig(imagem, format="png", bbox_inches="tight")
                st.download_button("📥 Baixar PNG", imagem.getvalue(), f"{nome}.png",
                                   "image/png", key=f"png_{nome}")
    plt.close("all")  # evita acumular figuras na memória a cada interação


def mostrar_tabelas(df):
    st.subheader("Tabelas")
    gerais = pd.DataFrame({
        "Idade": pnad.estatisticas(df, "V2009"),
        "Renda do trabalho (> 0)": pnad.estatisticas(pnad.com_renda(df), "Renda"),
    }).T
    por_instrucao = pnad.renda_por_grupo(df, "Instrucao")
    for titulo, tabela, arquivo in [
        ("Estatísticas descritivas", gerais, "estatisticas_globais.csv"),
        ("Renda por curso mais elevado", por_instrucao, "renda_por_instrucao.csv"),
    ]:
        st.markdown(f"##### {titulo}")
        st.dataframe(tabela.round(2))
        st.download_button("📥 Baixar CSV", tabela.to_csv().encode("utf-8-sig"),
                           arquivo, "text/csv", key=arquivo)


def main():
    st.set_page_config(page_title="Dashboard PNAD", page_icon="📊", layout="wide")
    st.title("📊 Perfil Socioeconômico — PNAD Contínua")
    try:
        versao = pnad.CSV_PADRAO.stat().st_mtime if pnad.CSV_PADRAO.exists() else 0
        df = carregar_dados(versao)
    except (FileNotFoundError, ValueError) as erro:
        st.error(str(erro))
        st.stop()

    df = filtrar(df)
    if df.empty:
        st.warning("Nenhum dado para os filtros selecionados.")
        st.stop()

    mostrar_indicadores(df)
    mostrar_graficos(df)
    mostrar_tabelas(df)
    st.caption(
        "Estimativas ponderadas por V1028. Renda = rendimento efetivo de todos os trabalhos, "
        "em valores nominais (sem deflação). Grupos com menos de 30 registros são omitidos das "
        "comparações de renda. O curso mais elevado só é informado para quem não está estudando."
    )


main()
