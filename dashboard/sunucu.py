"""Paneli ve verisini yerel olarak sunar. Yalnızca bu bilgisayardan erişilir.

Kullanım: python -m dashboard [--port 8501] [--tarayici-acma]
"""
import argparse
import csv
import json
import math
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pandas as pd

from simulasyon.calistir import ozet
from simulasyon.protokoller import ONAYSIZ, PROTOKOLLER, Kosul, kosu

from .arduino import Arduino
from .esp32 import SunumSureci
from .veri import ADLAR, KOSUL, OLCUTLER, karsilastir, oku, ozetle

WEB = Path(__file__).parent / "web"
SONUC = Path(__file__).resolve().parents[1] / "sonuclar"
CANLI_TEKRAR, CANLI_MESAJ = 5, 500
VERI_DOSYALARI = ("simulasyon.csv", "esp32.csv", "simulasyon_dagilim.csv")
SINIR = {"veri_bayt": (32, 1024), "kayip_yuzde": (0, 40), "rtt_ms": (5, 500),
         "bant_kbps": (50, 1000), "aralik_ms": (20, 2000)}


def temiz(x):
    """NaN, JSON'da yoktur; ölçülmeyen değer null gider."""
    if isinstance(x, dict):
        return {k: temiz(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [temiz(v) for v in x]
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def satirlar(d):
    """Koşul ve protokol başına bir satır; her ölçüt için değer, en düşük, en yüksek."""
    cikti = {}
    for olcut in OLCUTLER:
        for r in ozetle(d, olcut).to_dict("records"):
            anahtar = (r["deney"], *(r[k] for k in KOSUL), r["protokol"])
            s = cikti.setdefault(anahtar, {k: r[k] for k in ("deney", *KOSUL, "protokol")})
            s[olcut] = {"deger": r["deger"], "en_dusuk": r["en_dusuk"],
                        "en_yuksek": r["en_yuksek"], "tekrar": int(r["tekrar"])}
    return list(cikti.values())


def veri_hazirla(klasor=SONUC):
    sim = oku(klasor / "simulasyon.csv", "simulasyon")
    if sim.empty:
        raise ValueError("simulasyon.csv yok. Önce python -m simulasyon.calistir çalıştırın.")
    esp = oku(klasor / "esp32.csv", "esp32")
    dagilim = {}
    if (yol := klasor / "simulasyon_dagilim.csv").exists():
        for p, g in pd.read_csv(yol).groupby("protokol"):
            dagilim[p] = g[["islem_ms", "yuzdelik"]].values.tolist()
    fark = []
    for olcut in OLCUTLER:
        for r in karsilastir(sim, esp, olcut).to_dict("records"):
            fark.append(r | {"olcut": olcut})
    return temiz({
        "adlar": ADLAR, "onaysiz": list(ONAYSIZ),
        "olcutler": {k: {"ad": a, "birim": b, "ondalik": o} for k, (a, b, o) in OLCUTLER.items()},
        "sim": satirlar(sim), "esp": satirlar(esp), "fark": fark, "dagilim": dagilim,
        "meta": {"sim_kosu": len(sim), "sim_mesaj": int(sim["gonderilen"].sum()),
                 "sim_tekrar": int(sim["tekrar"].max()),
                 "esp_kosu": len(esp), "esp_mesaj": int(esp["gonderilen"].sum())},
        "sinir": SINIR,
    })


def veri_surumu(klasor):
    imza = {}
    for ad in VERI_DOSYALARI:
        try:
            bilgi = (klasor / ad).stat()
        except FileNotFoundError:
            continue
        imza[ad] = [str(bilgi.st_mtime_ns), bilgi.st_size]
    return {"surum": imza, "zaman_ms": max((int(s[0]) // 1_000_000 for s in imza.values()), default=None)}


def guncel_veri(klasor):
    once = veri_surumu(klasor)
    # Yazımı bitmemiş son satırı pandas eksik hücrelerle kabul edebilir.
    for ad, (_, boyut) in once["surum"].items():
        with (klasor / ad).open("rb") as f:
            if boyut:
                f.seek(-1, 2)
            if f.read(1) != b"\n":
                raise ValueError(f"{ad}: Dosya yazımı tamamlanmadı.")
        with (klasor / ad).open(encoding="utf-8-sig", newline="") as f:
            satir = csv.reader(f, strict=True)
            baslik = next(satir)
            ilk = next((s for s in satir if s), [])
            if len(ilk) != len(baslik) or not ilk or any(len(s) != len(baslik) for s in satir if s):
                raise ValueError(f"{ad}: Eksik satır var.")
    veri = veri_hazirla(klasor)
    if once != veri_surumu(klasor):
        raise ValueError("Sonuç dosyaları değişiyor. Yeniden denenecek.")
    return veri | once


def canli_kosu(istek):
    """Kullanıcının seçtiği koşulu altı ayarda çalıştırır."""
    if not isinstance(istek, dict):
        raise ValueError("Geçersiz istek")
    degerler = {}
    for ad, (alt, ust) in SINIR.items():
        x = istek.get(ad)
        if isinstance(x, bool) or not isinstance(x, (int, float)) or not alt <= x <= ust:
            raise ValueError(f"{ad} {alt} ile {ust} arasında olmalı")
        degerler[ad] = x
    degerler["veri_bayt"] = int(degerler["veri_bayt"])
    tohum = istek.get("tohum", 1)
    if isinstance(tohum, bool) or not isinstance(tohum, int):
        raise ValueError("tohum tam sayı olmalı")
    ks = Kosul(**degerler)
    ozetler, seri = [], {}
    for p in PROTOKOLLER:
        for t in range(1, CANLI_TEKRAR + 1):
            k = kosu(p, ks, CANLI_MESAJ, f"canli-{tohum}-{t}")
            ozetler.append(ozet("canli", p, ks, t, k))
            if t == 1:
                seri[p] = [round(k.teslim[i], 1) if i in k.teslim else None
                           for i in range(CANLI_MESAJ)]
    d = pd.DataFrame(ozetler)
    for s in ("teslim_p50_ms", "teslim_p95_ms", "islem_p50_ms", "islem_p95_ms", "bayt_mesaj",
              "enerji_mj_mesaj"):
        d[s] = pd.to_numeric(d[s], errors="coerce")
    d["teslim_orani"] = 100 * d["teslim"] / d["gonderilen"]
    return temiz({"satirlar": satirlar(d), "seri": seri, "tekrar": CANLI_TEKRAR,
                  "mesaj": CANLI_MESAJ})


class Istek(SimpleHTTPRequestHandler):
    extensions_map = SimpleHTTPRequestHandler.extensions_map | {
        ".js": "text/javascript", ".woff2": "font/woff2"}

    def __init__(self, *a, sonuc=SONUC, arduino=None, esp32=None, **k):
        self.sonuc = sonuc
        self.arduino = arduino
        self.esp32 = esp32
        super().__init__(*a, directory=str(WEB), **k)

    def _json(self, kod, govde):
        b = json.dumps(govde, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(kod)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _yanitla(self, is_, hata_kodu):
        try:
            kod, govde = 200, is_()
        except (ValueError, KeyError, OSError, csv.Error) as hata:
            kod, govde = hata_kodu, {"hata": str(hata)}
        try:
            self._json(kod, govde)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path == "/api/veri":
            self._yanitla(lambda: guncel_veri(self.sonuc), 500)
        elif self.path == "/api/veri-surumu":
            self._yanitla(lambda: veri_surumu(self.sonuc), 500)
        elif self.path == "/api/esp32-canli":
            self._yanitla(self.esp32.durum, 503)
        else:
            super().do_GET()

    def do_POST(self):
        if self.path not in ("/api/kosu", "/api/arduino", "/api/esp32-canli", "/api/esp32-hazirlik", "/api/esp32-bul"):
            return self._json(404, {"hata": "Bulunamadı"})
        # Başka sitelerin tarayıcı üzerinden istek göndermesini engeller.
        if self.headers.get_content_type() != "application/json":
            return self._json(415, {"hata": "JSON bekleniyor"})
        boy = self.headers.get("Content-Length", "")
        if not boy.isdigit() or int(boy) > 2000:
            return self._json(413, {"hata": "İstek çok büyük"})
        ham = self.rfile.read(int(boy))
        is_ = {"/api/kosu": canli_kosu, "/api/arduino": self.arduino.istek,
               "/api/esp32-canli": self.esp32.baslat, "/api/esp32-hazirlik": self.esp32.kontrol,
               "/api/esp32-bul": self.esp32.bul}[self.path]
        self._yanitla(lambda: is_(json.loads(ham)), 400)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass


class PanelSunucusu(ThreadingHTTPServer):
    def server_close(self):
        self.arduino.kapat()
        super().server_close()


def sunucu(port, sonuc=SONUC, arduino=None):
    arduino = arduino if arduino is not None else Arduino()
    s = PanelSunucusu(("127.0.0.1", port),
                      partial(Istek, sonuc=sonuc, arduino=arduino, esp32=SunumSureci(sonuc)))
    s.arduino = arduino
    arduino.baslat()
    return s


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--port", type=int, default=8501)
    a.add_argument("--tarayici-acma", action="store_true", help="Tarayıcıyı kendiliğinden açma")
    a = a.parse_args()
    adres = f"http://localhost:{a.port}"
    with sunucu(a.port) as s:
        print(f"Panel: {adres}  (durdurmak için Ctrl+C)", flush=True)
        if not a.tarayici_acma:
            webbrowser.open(adres)
        try:
            s.serve_forever()
        except KeyboardInterrupt:
            pass
