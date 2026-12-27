"""Dashboard Streamlit. Execute com: pnad dashboard"""
import pandas as pd
import streamlit as st

from pnad_continua import destaques, graficos_interativos, indicadores
from pnad_continua import estatisticas as pnad

ABAS = {
    "Renda": ["faixas_rendimento", "mediana_sexo", "hora_sexo", "evolucao_sexo"],
    "Escolaridade": ["faixas_por_curso", "mediana_instrucao", "hora_instrucao", "populacao_instrucao"],
    "Demografia": ["piramide_etaria", "renda_idade", "idade", "populacao_raca", "horas_habituais"],
    "Setores (CNAE)": ["setores_dispersao", "saude_comparacao", "mulheres_setor",
                       "setores_ocupacao", "setores_renda"],
    "Desigualdade": ["lorenz", "calor_raca_sexo", "decimos_renda", "razao_sexo_instrucao", "media_raca"],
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
    disponiveis = {i.chave: i for i in indicadores.calcular(df)}
    frases = destaques.gerar(disponiveis.values())
    for aba, (nome, chaves) in zip(st.tabs(list(ABAS)), ABAS.items(), strict=True):
        with aba:
            if frases[nome]:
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


def mostrar_tabelas(df):
    st.subheader("Estatísticas descritivas")
    tabela = indicadores.resumo(df)
    st.dataframe(tabela.round(2))
    st.download_button("📥 Baixar CSV", tabela.to_csv().encode("utf-8-sig"),
                       "estatisticas_globais.csv", "text/csv", key="csv_resumo")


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
