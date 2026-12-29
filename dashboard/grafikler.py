"""Plotly grafikleri. Renk protokole aittir; filtre değişse de aynı kalır."""
from math import log10

import plotly.graph_objects as go

from .veri import ADLAR, OLCUTLER

RENK = dict(zip(ADLAR, ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]))
KAYNAK_RENK = {"simulasyon": "#257de0", "esp32": "#f47230"}
IZGARA = "#ececec"


def _bicim(f, yukseklik=380, **ek):
    f.update_layout(height=yukseklik, margin=dict(l=8, r=16, t=16, b=8), paper_bgcolor="#ffffff",
                    plot_bgcolor="#ffffff", font=dict(color="#666666", size=13), separators=",.",
                    hoverlabel=dict(bgcolor="#ffffff", font_color="#191919"),
                    legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title=None), **ek)
    f.update_xaxes(gridcolor=IZGARA, zeroline=False, automargin=True)
    f.update_yaxes(gridcolor=IZGARA, zeroline=False, automargin=True)
    return f


def _log(f, eksen, degerler):
    """Logaritmik ekseni 1, 2, 5 katlarıyla yazar; aralık genişse yalnızca 10 katlarıyla."""
    alt, ust = min(degerler), max(degerler)
    katlar = (1,) if eksen == "x" else (1, 2, 5)
    isaret = [k * 10**u for u in range(-1, 7) for k in katlar]
    isaret = [i for i in isaret if alt / 10 < i < ust * 10]
    getattr(f, f"update_{eksen}axes")(
        type="log", range=[log10(alt / 1.4), log10(ust * 1.4)], tickvals=isaret, ticktext=[f"{i:,.10g}".replace(",", ".") for i in isaret])


def cizgi(t, x, x_adi, olcut, log, aralik):
    ad, birim, ondalik = OLCUTLER[olcut]
    f = go.Figure()
    for p in [p for p in ADLAR if p in set(t["protokol"])]:
        s = t[t["protokol"] == p]
        mqtt = p.startswith("MQTT")
        f.add_scatter(
            x=s[x], y=s["deger"], name=ADLAR[p], mode="lines+markers",
            line=dict(color=RENK[p], width=2, dash="dash" if mqtt else "solid"),
            marker=dict(size=9, symbol="square" if mqtt else "circle",
                        line=dict(color="#ffffff", width=2)),
            error_y=dict(type="data", symmetric=False, array=s["en_yuksek"] - s["deger"],
                         arrayminus=s["deger"] - s["en_dusuk"], thickness=1, width=3,
                         visible=aralik),
            customdata=s[["en_dusuk", "en_yuksek"]],
            hovertemplate=(f"%{{y:,.{ondalik}f}} {birim} "
                           f"(%{{customdata[0]:,.{ondalik}f}} - %{{customdata[1]:,.{ondalik}f}})"))
    _bicim(f, 460, hovermode="x unified")
    f.update_xaxes(title=x_adi, tickvals=sorted(t[x].unique()))
    f.update_yaxes(title=f"{ad} ({birim})")
    if log:
        _log(f, "y", t["deger"])
    return f


def nokta(t, olcut):
    """Değer (nokta) ve aralığı (çizgi), logaritmik."""
    ad, birim, ondalik = OLCUTLER[olcut]
    f = go.Figure()
    for r in t.itertuples():
        y, renk = ADLAR[r.protokol], RENK[r.protokol]
        f.add_scatter(x=[r.en_dusuk, r.en_yuksek], y=[y, y], mode="lines", showlegend=False,
                      line=dict(color=renk, width=2), hoverinfo="skip")
        f.add_scatter(x=[r.deger], y=[y], mode="markers+text", showlegend=False,
                      marker=dict(color=renk, size=12, line=dict(color="#ffffff", width=2)),
                      text=f"{r.deger:,.0f}".replace(",", "."), textposition="top center",
                      textfont_color="#191919",
                      hovertemplate=(f"{y}: %{{x:,.{ondalik}f}} {birim}<br>Tekrarlar: "
                                     f"{r.en_dusuk:.0f} - {r.en_yuksek:.0f}<extra></extra>"))
    _bicim(f, 360)
    f.update_xaxes(title=f"{ad} ({birim}), logaritmik")
    f.update_yaxes(autorange="reversed", showgrid=False)
    _log(f, "x", [*t["en_dusuk"], *t["en_yuksek"]])
    return f


def cubuk(t, olcut):
    ad, birim, ondalik = OLCUTLER[olcut]
    f = go.Figure(go.Bar(
        x=t["deger"], y=t["protokol"].map(ADLAR), orientation="h", width=0.45,
        marker=dict(color=t["protokol"].map(RENK), cornerradius=4),
        text=[f"{v:,.0f}".replace(",", ".") for v in t["deger"]], textposition="outside",
        textfont_color="#191919", cliponaxis=False,
        hovertemplate=f"%{{y}}: %{{x:,.{ondalik}f}} {birim}<extra></extra>"))
    _bicim(f, 360)
    f.update_xaxes(title=f"{ad} ({birim})", rangemode="tozero")
    f.update_yaxes(autorange="reversed", showgrid=False)
    return f


def dagilim(d):
    f = go.Figure()
    for p in [p for p in ADLAR if p in set(d["protokol"])]:
        s = d[d["protokol"] == p]
        f.add_scatter(x=s["islem_ms"], y=s["yuzdelik"], name=ADLAR[p], mode="lines",
                      line=dict(color=RENK[p], width=2,
                                dash="dash" if p.startswith("MQTT") else "solid"),
                      hovertemplate="Mesajların %%{y} kadarı en çok %{x:,.0f} ms")
    _bicim(f, 460)
    f.update_xaxes(title="İşlem gecikmesi (ms), logaritmik")
    f.update_yaxes(title="Mesajların yüzdesi", range=[0, 100])
    _log(f, "x", d["islem_ms"])
    return f


def iki_kaynak(t, olcut):
    ad, birim, ondalik = OLCUTLER[olcut]
    f = go.Figure()
    for sutun, isim in (("simulasyon", "Simülasyon"), ("esp32", "ESP32 ölçümü")):
        f.add_bar(x=t["etiket"], y=t[sutun], name=isim,
                  marker=dict(color=KAYNAK_RENK[sutun], cornerradius=4),
                  hovertemplate=f"{isim}: %{{y:,.{ondalik}f}} {birim}<extra></extra>")
    _bicim(f, 420, barmode="group", bargap=0.5, bargroupgap=0.06)
    f.update_yaxes(title=f"{ad} ({birim})", rangemode="tozero")
    return f
