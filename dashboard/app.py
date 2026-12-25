"""MQTT ve CoAP karşılaştırma paneli.

Çalıştırma: streamlit run dashboard/app.py
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

KOK = Path(__file__).resolve().parents[1]
if str(KOK) not in sys.path:
    sys.path.insert(0, str(KOK))

from dashboard import grafikler as g  # noqa: E402
from dashboard.veri import ADLAR, KOSUL, OLCUTLER, karsilastir, oku, ozetle  # noqa: E402

SONUC = KOK / "sonuclar"
DENEYLER = {
    "kayip": ("Paket kaybı", "kayip_yuzde", "Paket kaybı (%)"),
    "rtt": ("Ağ gecikmesi", "rtt_ms", "Gidiş dönüş süresi (ms)"),
    "boyut": ("Veri boyutu", "veri_bayt", "Veri boyutu (B)"),
    "aralik": ("Gönderim aralığı", "aralik_ms", "İki mesaj arası (ms)"),
    "zor": ("Kötü bağlantı", None, None),
}
YETERLI_TESLIM = 99.0


def sayi(x, ondalik=0, birim=""):
    """Türkçe sayı biçimi. Ölçülmeyen değer 0 değil, 'Ölçülmedi' görünür."""
    if x is None or pd.isna(x):
        return "Ölçülmedi"
    s = f"{x:,.{ondalik}f}".translate(str.maketrans(",.", ".,"))
    return f"%{s}" if birim == "%" else f"{s} {birim}".strip()


@st.cache_data
def yukle(yol, kaynak, _degisim):
    return oku(yol, kaynak)


def dosya(ad, kaynak):
    yol = SONUC / ad
    return yukle(str(yol), kaynak, yol.stat().st_mtime_ns if yol.exists() else 0)


def kosul_metni(r):
    return (f"{r['veri_bayt']:.0f} B veri, %{r['kayip_yuzde']:g} kayıp, {r['rtt_ms']:g} ms RTT, "
            f"{r['bant_kbps']:g} kbps, {r['aralik_ms']:g} ms aralık")


def ozet_sekmesi(sim):
    d = sim[sim["deney"] == "kayip"]
    kayip = st.segmented_control(
        "Paket kaybı", sorted(d["kayip_yuzde"].unique()), default=20.0,
        format_func=lambda x: f"%{x:g}", key="ozet_kayip", required=True)
    d = d[d["kayip_yuzde"] == kayip]
    st.caption(f"Kaynak: simülasyon. {kosul_metni(d.iloc[0])}. Değerler {d['tekrar'].nunique()} "
               "tekrarın medyanıdır; teslim oranı bütün mesajlar üzerindendir.")

    tablo = pd.DataFrame({o: ozetle(d, o).set_index("protokol")["deger"]
                          for o in ("teslim_orani", "teslim_p95_ms", "islem_p95_ms", "bayt_mesaj")})
    tablo = tablo.reindex([p for p in ADLAR if p in tablo.index])
    guvenilir = tablo[tablo["teslim_orani"] >= YETERLI_TESLIM]
    st.markdown(f"**Mesajların en az %{YETERLI_TESLIM:.0f} kadarını teslim eden ayarlar arasında**")
    for sutun, (olcut, baslik) in zip(st.columns(3), [
            ("teslim_p95_ms", "En hızlı teslim (p95)"),
            ("islem_p95_ms", "En hızlı işlem (p95)"),
            ("bayt_mesaj", "En az trafik")]):
        en_iyi = guvenilir[olcut].min()
        # Aynı değere yuvarlananlar birlikte gösterilir; yapay kazanan çıkmasın.
        esit = [ADLAR[p] for p, v in guvenilir[olcut].items() if round(v) == round(en_iyi)]
        with sutun.container(border=True):
            st.metric(baslik, sayi(en_iyi, 0, OLCUTLER[olcut][1]))
            st.caption(", ".join(esit))
    st.caption("Onaysız ayarlarda (CoAP NON, MQTT QoS 0) işlem süresi teslimde biter. Onaylı "
               "ayarlarda son onayı da içerir. Teslim süresi altı ayarda da aynı şeyi ölçer.")

    sol, sag = st.columns(2)
    with sol:
        st.subheader("Teslim gecikmesi p95")
        st.plotly_chart(g.nokta(ozetle(d, "teslim_p95_ms"), "teslim_p95_ms"), theme=None,
                        key="ozet_gecikme")
        st.caption("Nokta medyan, çizgi en düşük ve en yüksek tekrar.")
    with sag:
        st.subheader("Teslim edilen mesaj başına trafik")
        st.plotly_chart(g.cubuk(ozetle(d, "bayt_mesaj"), "bayt_mesaj"), theme=None,
                        key="ozet_bayt")
        st.caption("Başlıklar, onaylar, tekrarlar ve kaybolan paketler dahil.")

    goster = pd.DataFrame({
        OLCUTLER[o][0]: [sayi(v, OLCUTLER[o][2], OLCUTLER[o][1]) for v in tablo[o]] for o in tablo})
    goster.insert(0, "Ayar", [ADLAR[p] for p in tablo.index])
    st.dataframe(goster, hide_index=True, width="stretch")


def simulasyon_sekmesi(sim):
    a, b = st.columns(2)
    deney = a.selectbox("Deney", list(DENEYLER), format_func=lambda x: DENEYLER[x][0])
    d = sim[sim["deney"] == deney]
    secili = st.pills("Protokoller", list(ADLAR), selection_mode="multi", default=list(ADLAR),
                      format_func=ADLAR.get, key="sim_protokol")
    if not secili:
        st.info("En az bir protokol seçin.")
        return
    d = d[d["protokol"].isin(secili)]

    if deney == "zor":
        b.selectbox("Ölçüm", ["İşlem gecikmesi dağılımı"], disabled=True)
        dag = pd.read_csv(SONUC / "simulasyon_dagilim.csv")
        st.plotly_chart(g.dagilim(dag[dag["protokol"].isin(secili)]), theme=None, key="sim_dagilim")
        st.caption(f"{kosul_metni(d.iloc[0])}. Bütün tekrarlar birleştirildi, %1 - %99 arası.")
        return

    _, x, x_adi = DENEYLER[deney]
    olcut = b.selectbox("Ölçüm", [o for o in OLCUTLER if o != "enerji_mj_mesaj"],
                        format_func=lambda o: OLCUTLER[o][0])
    aralik = st.toggle("Tekrarlar arasındaki farkı göster", key="sim_aralik")
    t = ozetle(d, olcut)
    log = olcut.endswith("_ms")
    st.plotly_chart(g.cizgi(t, x, x_adi, olcut, log, aralik), theme=None, key="sim_cizgi")
    sabit = [s for s in KOSUL if s != x]
    adlar = {"veri_bayt": "{:g} B veri", "kayip_yuzde": "%{:g} kayıp", "rtt_ms": "{:g} ms RTT",
             "bant_kbps": "{:g} kbps", "aralik_ms": "{:g} ms aralık"}
    st.caption("Sabitler: " + ", ".join(adlar[s].format(d.iloc[0][s]) for s in sabit)
               + (". Dikey eksen logaritmik." if log else "."))
    with st.expander("Tablo"):
        pivot = t.pivot(index=x, columns="protokol", values="deger")[
            [p for p in ADLAR if p in secili]]
        ondalik = OLCUTLER[olcut][2]
        pivot = pivot.map(lambda v: sayi(v, ondalik)).rename(columns=ADLAR)
        pivot.index = [f"{i:g}" for i in pivot.index]
        st.dataframe(pivot.rename_axis(x_adi), width="stretch")


def esp_sekmesi(sim, esp):
    if esp.empty:
        st.info("ESP32 ölçümü henüz yok. `sonuclar/esp32.csv` eklendiğinde aynı koşullar burada "
                "yan yana görünecek.")
        hedef = pd.DataFrame([
            {"Protokol": ADLAR[p], "Paket kaybı": f"%{k}",
             **{OLCUTLER[o][0]: sayi(
                 ozetle(sim[(sim.deney == "kayip") & (sim.kayip_yuzde == k)
                            & (sim.protokol == p)], o)["deger"].iloc[0],
                 OLCUTLER[o][2], OLCUTLER[o][1])
                for o in ("islem_p95_ms", "teslim_orani", "bayt_mesaj")},
             "ESP32": "Ölçülmedi"}
            for k in (0, 20) for p in ("MQTT_QOS1", "COAP_CON_AYARLI")])
        st.markdown("**İlk ölçülecek koşullar ve simülasyon değerleri**")
        st.dataframe(hedef, hide_index=True, width="stretch")
        return
    olcut = st.selectbox("Ölçüm", [o for o in OLCUTLER if o != "enerji_mj_mesaj"],
                         format_func=lambda o: OLCUTLER[o][0], key="esp_olcut")
    t = karsilastir(sim, esp, olcut)
    degisen = [k for k in KOSUL if t[k].nunique() > 1]
    birim = {"veri_bayt": "{:g} B", "kayip_yuzde": "%{:g} kayıp", "rtt_ms": "{:g} ms RTT",
             "bant_kbps": "{:g} kbps", "aralik_ms": "{:g} ms aralık"}
    t["etiket"] = [", ".join([ADLAR[r["protokol"]], *(birim[k].format(r[k]) for k in degisen)])
                   for _, r in t.iterrows()]
    st.plotly_chart(g.iki_kaynak(t, olcut), theme=None, key="esp_grafik")
    _, b, o = OLCUTLER[olcut]
    st.dataframe(pd.DataFrame({
        "Koşul": t["etiket"],
        "Simülasyon": [sayi(v, o, b) if pd.notna(v) else "Karşılığı yok" for v in t["simulasyon"]],
        "ESP32 ölçümü": [sayi(v, o, b) for v in t["esp32"]],
        "Fark": [sayi(v, o, "puan" if b == "%" else b) if pd.notna(v) else "-" for v in t["fark"]],
        "Fark (%)": [sayi(v, 1, "%") if pd.notna(v) else "-" for v in t["fark_yuzde"]],
    }), hide_index=True, width="stretch")
    st.caption("Fark = ESP32 - simülasyon. Gecikme ve bayt tekrarların medyanı, teslim oranı "
               "bütün mesajlar üzerindendir.")


def enerji_sekmesi(esp):
    olculen = esp.dropna(subset=["enerji_mj_mesaj"])
    if olculen.empty:
        st.info("Enerji henüz ölçülmedi. Simülasyon enerji hesaplamaz, bu yüzden tahmini değer "
                "gösterilmiyor. Uno ve INA219 kayıtları eklenince bu ekran dolacak.")
        return
    t = ozetle(olculen, "enerji_mj_mesaj")
    kayip = st.segmented_control("Paket kaybı", sorted(t["kayip_yuzde"].unique()),
                                 default=t["kayip_yuzde"].min(), key="enerji_kayip",
                                 format_func=lambda x: f"%{x:g}", required=True)
    t = t[t["kayip_yuzde"] == kayip]
    st.plotly_chart(g.cubuk(t, "enerji_mj_mesaj"), theme=None, key="enerji_grafik")
    st.caption("ESP32'nin toplam tüketimi teslim edilen mesaj sayısına bölünür. Wi-Fi'ın boştaki "
               "tüketimi de dahildir.")


def yontem_sekmesi(sim, esp):
    st.markdown("""
**Ölçümler**
- **Teslim oranı:** sunucuya en az bir kez ulaşan mesajların payı.
- **Teslim gecikmesi:** gönderimden sunucudaki uygulamanın mesajı almasına kadar.
- **İşlem gecikmesi:** onaylı ayarlarda son onaya, onaysızlarda teslime kadar.
- **p95:** mesajların %95'i bu süreden kısa sürede tamamlanır.
- **Bayt / mesaj:** başlıklar, onaylar, tekrarlar ve kaybolan paketler dahil toplam trafik.

**Özetler.** Her değer tekrarların medyanıdır. Yüksek kayıpta tek bir uzun TCP beklemesi ortalamayı
değiştirebildiği için ortalama kullanılmaz. Teslim oranı bütün mesajlar üzerinden hesaplanır.

**Simülasyonun sınırları**
- Kayıplar birbirinden bağımsızdır, gerçek ağda gruplaşabilir.
- TCP modelinde SACK, gecikmeli ACK ve TCP seçenekleri yoktur.
- CoAP CON aynı anda birden çok açık istek gönderebilir. Bu, yüksek kayıpta CoAP'ın lehinedir.
- Şifreleme ve enerji modellenmez.
""")
    st.dataframe(pd.DataFrame([
        {"Kaynak": "Simülasyon", "Koşu": sayi(len(sim)), "Mesaj": sayi(sim["gonderilen"].sum())},
        {"Kaynak": "ESP32", "Koşu": sayi(len(esp)), "Mesaj": sayi(esp["gonderilen"].sum())},
    ]), hide_index=True)


def main():
    st.set_page_config("MQTT ve CoAP", ":material/network_check:", layout="wide")
    st.title("MQTT ve CoAP karşılaştırması")
    try:
        sim, esp = dosya("simulasyon.csv", "simulasyon"), dosya("esp32.csv", "esp32")
    except ValueError as hata:
        st.error(f"Sonuç dosyası okunamadı. {hata}")
        st.stop()
    if sim.empty:
        st.error("`sonuclar/simulasyon.csv` yok. Önce `python -m simulasyon.calistir` çalıştırın.")
        st.stop()
    s = st.tabs(["Özet", "Simülasyon", "Simülasyon ve ESP32", "Enerji", "Yöntem"])
    with s[0]:
        ozet_sekmesi(sim)
    with s[1]:
        simulasyon_sekmesi(sim)
    with s[2]:
        esp_sekmesi(sim, esp)
    with s[3]:
        enerji_sekmesi(esp)
    with s[4]:
        yontem_sekmesi(sim, esp)


main()
