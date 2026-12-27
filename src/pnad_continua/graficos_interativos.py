"""Versão interativa (Plotly) dos indicadores, usada no dashboard."""
import math

import plotly.graph_objects as go
from plotly.colors import sample_colorscale

COR = "#20B2AA"


def _abreviar(texto, limite=45):
    return texto if len(texto) <= limite else texto[: limite - 1].rstrip() + "…"


CORES = {"Homem": COR, "Mulher": "#E07A5F"}


def _estilo(fig, indicador, altura=450):
    fig.update_layout(
        title={"text": f"{indicador.titulo}<br><sup>{indicador.base}</sup>"},
        separators=",.", height=altura, margin={"t": 80},
    )
    return fig


def _linha(ind):
    x = [str(i) for i in ind.tabela.index]
    modelo = "%{x}<br>R$ %{y:,.2f}" if ind.unidade == "reais" else "%{x}<br>%{y:,.0f} pessoas"
    fig = go.Figure([go.Scatter(x=x, y=ind.tabela[c], name=c, mode="lines+markers",
                                line={"color": CORES.get(c)},
                                hovertemplate=modelo) for c in ind.tabela.columns])
    fig.update_xaxes(type="category")
    fig.update_yaxes(title=ind.eixo, rangemode="tozero")
    return _estilo(fig, ind)


def _empilhada(ind):
    y = list(ind.tabela.index)
    fig = go.Figure()
    for i, faixa in enumerate(ind.tabela.columns):
        cor = sample_colorscale("Viridis", i / max(len(ind.tabela.columns) - 1, 1))[0]
        fig.add_bar(x=ind.tabela[faixa], y=y, name=faixa, orientation="h", marker_color=cor,
                    hovertemplate="%{y}<br>%{x:,.1f}%")
    legenda = {"orientation": "h", "traceorder": "normal", "yanchor": "bottom", "y": 1.02, "x": 0}
    fig.update_layout(barmode="stack", legend=legenda)
    fig.update_xaxes(title="% das pessoas de cada curso", range=[0, 100])
    fig.update_yaxes(automargin=True, autorange="reversed")
    _estilo(fig, ind, max(450, 40 * len(y) + 250))
    return fig.update_layout(margin={"t": 150})


def _piramide(ind):
    fig = go.Figure()
    for sexo, sinal in [("Homem", -1), ("Mulher", 1)]:
        if sexo in ind.tabela:
            valores = ind.tabela[sexo]
            fig.add_bar(x=sinal * valores, y=list(ind.tabela.index), name=sexo, orientation="h",
                        marker_color=CORES[sexo], customdata=valores,
                        hovertemplate="%{y} anos<br>%{customdata:,.0f} pessoas")
    maximo = float(ind.tabela.max().max())
    ordem = 10 ** math.floor(math.log10(maximo / 2)) if maximo > 0 else 1
    passo = math.ceil(maximo / 2 / ordem) * ordem  # marcas em números redondos
    marcas = [passo * f for f in (-2, -1, 0, 1, 2)]
    fig.update_xaxes(title=ind.eixo, tickvals=marcas,
                     ticktext=[f"{abs(v):,.0f}".replace(",", ".") for v in marcas])
    fig.update_layout(barmode="relative", bargap=0.1)
    return _estilo(fig, ind, 550)


def _dispersao(ind):
    t = ind.tabela
    fig = go.Figure(go.Scatter(
        x=t["Mulheres (%)"], y=t["Mediana"], mode="markers", text=list(t.index),
        customdata=t["Pessoas"],
        marker={"size": t["Pessoas"], "sizemode": "area", "color": COR, "opacity": 0.65,
                "sizeref": 2 * t["Pessoas"].max() / 55**2, "sizemin": 5},
        hovertemplate="<b>%{text}</b><br>Mulheres: %{x:,.1f}%<br>Mediana: R$ %{y:,.2f}"
                      "<br>Pessoas: %{customdata:,.0f}<extra></extra>"))
    fig.update_xaxes(title="Mulheres no setor (%)")
    fig.update_yaxes(title="Renda mediana (R$)")
    return _estilo(fig, ind, 550)


def _calor(ind):
    t = ind.tabela.astype(float)
    fig = go.Figure(go.Heatmap(
        z=t.to_numpy(), x=list(t.columns), y=list(t.index), colorscale="YlGnBu",
        texttemplate="R$ %{z:,.0f}", colorbar={"title": "R$"}, hoverongaps=False,
        hovertemplate="%{y}, %{x}<br>R$ %{z:,.2f}<extra></extra>"))
    fig.update_yaxes(autorange="reversed", automargin=True)
    return _estilo(fig, ind)


def _lorenz(ind):
    x = list(ind.tabela.index)
    fig = go.Figure([
        go.Scatter(x=x, y=ind.tabela["Renda acumulada"], name="Distribuição real",
                   line={"color": COR},
                   hovertemplate="%{x}% da população<br>%{y:,.1f}% da renda<extra></extra>"),
        go.Scatter(x=[0, 100], y=[0, 100], name="Igualdade perfeita",
                   line={"dash": "dash", "color": "gray"}, hoverinfo="skip"),
    ])
    fig.update_xaxes(title="% da população (da menor para a maior renda)")
    fig.update_yaxes(title="% da renda total")
    return _estilo(fig, ind)


ESPECIAIS = {"linha": _linha, "empilhada": _empilhada, "piramide": _piramide,
             "dispersao": _dispersao, "calor": _calor, "lorenz": _lorenz}


def figura(indicador):
    if indicador.tipo in ESPECIAIS:
        return ESPECIAIS[indicador.tipo](indicador)
    serie = indicador.serie
    categorias = [str(c) for c in serie.index]
    valores = serie.tolist()
    horizontal = indicador.horizontal
    eixo = indicador.eixo
    formato = {"reais": "R$ %{VALOR:,.2f}", "pessoas": "%{VALOR:,.0f} pessoas",
               "percentual": "%{VALOR:,.1f}%"}[indicador.unidade]
    valor = "x" if horizontal else "y"
    categoria = "y" if horizontal else "x"

    fig = go.Figure(go.Bar(
        x=valores if horizontal else categorias,
        y=categorias if horizontal else valores,
        orientation="h" if horizontal else "v",
        marker_color=COR,
        hovertemplate=f"<b>%{{{categoria}}}</b><br>{formato.replace('VALOR', valor)}<extra></extra>",
    ))
    fig.update_layout(
        title={"text": f"{indicador.titulo}<br><sup>{indicador.base}</sup>"},
        separators=",.",  # padrão brasileiro: vírgula decimal e ponto de milhar
        height=max(450, 28 * len(categorias) + 150) if horizontal else 450,
        margin={"t": 80},
    )
    eixo_categorias = {
        "type": "category", "categoryorder": "array", "categoryarray": categorias,
        "tickmode": "array", "tickvals": categorias,
        "ticktext": [_abreviar(c) for c in categorias],  # o nome completo aparece no mouse
        "automargin": True, "title": None,
    }
    if horizontal:
        fig.update_yaxes(**eixo_categorias)
        fig.update_xaxes(title=eixo)
    else:
        fig.update_xaxes(**eixo_categorias)
        fig.update_yaxes(title=eixo)
    return fig
