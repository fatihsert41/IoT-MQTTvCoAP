"""Sonuç dosyalarını okur, özetler ve iki kaynağı eşleştirir. Arayüz kodu içermez."""
from pathlib import Path

import pandas as pd

KOSUL = ["veri_bayt", "kayip_yuzde", "rtt_ms", "bant_kbps", "aralik_ms"]
METIN = ["kaynak", "deney", "protokol"]
OLCUM = ["gonderilen", "teslim", "onaylanan", "teslim_p50_ms", "teslim_p95_ms",
         "islem_p50_ms", "islem_p95_ms", "bayt_mesaj", "enerji_mj_mesaj"]
SUTUNLAR = METIN + KOSUL + ["tekrar"] + OLCUM

ADLAR = {
    "COAP_NON": "CoAP NON",
    "COAP_CON_AYARLI": "CoAP CON ayarlı",
    "COAP_CON_RFC": "CoAP CON RFC",
    "MQTT_QOS0": "MQTT QoS 0",
    "MQTT_QOS1": "MQTT QoS 1",
    "MQTT_QOS2": "MQTT QoS 2",
}
# anahtar: (ad, birim, ondalık)
OLCUTLER = {
    "islem_p95_ms": ("İşlem gecikmesi p95", "ms", 0),
    "teslim_p95_ms": ("Teslim gecikmesi p95", "ms", 0),
    "islem_p50_ms": ("İşlem gecikmesi p50", "ms", 0),
    "teslim_orani": ("Teslim oranı", "%", 2),
    "bayt_mesaj": ("Bayt / mesaj", "B", 0),
    "enerji_mj_mesaj": ("Enerji / mesaj", "mJ", 1),
}


def oku(yol, kaynak):
    """Dosya yoksa boş tablo döner. Biçim bozuksa ValueError verir."""
    yol = Path(yol)
    if not yol.exists():
        return pd.DataFrame(columns=SUTUNLAR + ["teslim_orani", "onay_orani"])
    d = pd.read_csv(yol)
    eksik = [s for s in SUTUNLAR if s not in d.columns]
    if eksik:
        raise ValueError(f"{yol.name}: eksik sütun: {', '.join(eksik)}")
    if set(d["kaynak"]) - {kaynak}:
        raise ValueError(f"{yol.name}: kaynak sütunu yalnızca '{kaynak}' olmalı")
    if yabanci := set(d["protokol"]) - set(ADLAR):
        raise ValueError(f"{yol.name}: bilinmeyen protokol: {', '.join(map(str, yabanci))}")
    for s in KOSUL + ["tekrar"] + OLCUM:
        d[s] = pd.to_numeric(d[s], errors="raise").astype(float)
    if d[METIN + KOSUL + ["tekrar", "gonderilen", "teslim"]].isna().any().any():
        raise ValueError(f"{yol.name}: Eksik koşul veya mesaj sayısı")
    if (d["gonderilen"] <= 0).any() or not d["teslim"].between(0, d["gonderilen"]).all():
        raise ValueError(f"{yol.name}: teslim 0 ile gönderilen arasında olmalı")
    d["teslim_orani"] = 100 * d["teslim"] / d["gonderilen"]
    d["onay_orani"] = 100 * d["onaylanan"] / d["gonderilen"]
    return d


def ozetle(d, olcut):
    """Koşul ve protokol başına değer ile tekrarların en düşüğü ve en yükseği.

    Değer, tekrarların medyanıdır. Teslim oranı bütün mesajlar üzerinden hesaplanır;
    medyan birkaç kayıp mesajı gizleyip %100 gösterebilir.
    """
    g = d.dropna(subset=[olcut]).groupby(["deney", *KOSUL, "protokol"])
    t = g[olcut].agg(deger="median", en_dusuk="min", en_yuksek="max", tekrar="count")
    if olcut == "teslim_orani":
        t["deger"] = 100 * g["teslim"].sum() / g["gonderilen"].sum()
    t = t.reset_index()
    t["sira"] = t["protokol"].map(list(ADLAR).index).astype(int)
    return t.sort_values(["deney", *KOSUL, "sira"]).drop(columns="sira").reset_index(drop=True)


def karsilastir(sim, esp, olcut):
    """ESP32'nin ölçtüğü koşulları simülasyondaki aynı koşulla eşleştirir.

    Eşi olmayan veya ölçülmeyen değer boş kalır.
    """
    anahtar = ["deney", *KOSUL, "protokol"]

    def degerler(d, ad):
        return ozetle(d, olcut)[[*anahtar, "deger"]].rename(columns={"deger": ad})

    if esp.empty:
        return pd.DataFrame(columns=[*anahtar, "simulasyon", "esp32", "fark", "fark_yuzde"])
    t = esp[anahtar].drop_duplicates()
    t = t.merge(degerler(esp, "esp32"), "left", anahtar)
    t = t.merge(degerler(sim, "simulasyon"), "left", anahtar)
    t["fark"] = t["esp32"] - t["simulasyon"]
    t["fark_yuzde"] = 100 * t["fark"] / t["simulasyon"].where(t["simulasyon"] != 0)
    return t
