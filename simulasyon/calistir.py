"""Bütün deneyleri çalıştırır ve sonuclar/ klasörüne yazar.

Kullanım: python -m simulasyon.calistir [--tekrar 10] [--mesaj 1500] [--cikti sonuclar]
"""
import argparse
import csv
import os
import time
from dataclasses import asdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from .protokoller import ONAYSIZ, PROTOKOLLER, Kosul, kosu

SUTUNLAR = ["kaynak", "deney", "protokol", "veri_bayt", "kayip_yuzde", "rtt_ms", "bant_kbps",
            "aralik_ms", "tekrar", "gonderilen", "teslim", "onaylanan", "teslim_p50_ms",
            "teslim_p95_ms", "islem_p50_ms", "islem_p95_ms", "bayt_mesaj", "enerji_mj_mesaj"]


def kosullar():
    d = [("kayip", Kosul(kayip_yuzde=x)) for x in (0, 2, 5, 10, 15, 20, 25)]
    d += [("rtt", Kosul(kayip_yuzde=5, rtt_ms=x)) for x in (10, 25, 50, 100, 200)]
    d += [("boyut", Kosul(kayip_yuzde=5, veri_bayt=x)) for x in (32, 64, 128, 256, 512, 1024)]
    d += [("aralik", Kosul(kayip_yuzde=10, aralik_ms=x)) for x in (50, 100, 200, 500, 1000)]
    d += [("zor", Kosul(kayip_yuzde=10, rtt_ms=80, bant_kbps=125))]
    return d


def ozet(deney, protokol, kosul, tekrar, k):
    onaysiz = protokol in ONAYSIZ
    teslim = list(k.teslim.values())
    islem = teslim if onaysiz else list(k.onay.values())

    def yuzdelik(v, q):
        return round(float(np.percentile(v, q)), 3) if v else ""

    return {"kaynak": "simulasyon", "deney": deney, "protokol": protokol, **asdict(kosul),
            "tekrar": tekrar, "gonderilen": k.adet, "teslim": len(teslim),
            "onaylanan": "" if onaysiz else len(k.onay),
            "teslim_p50_ms": yuzdelik(teslim, 50), "teslim_p95_ms": yuzdelik(teslim, 95),
            "islem_p50_ms": yuzdelik(islem, 50), "islem_p95_ms": yuzdelik(islem, 95),
            "bayt_mesaj": round(k.bayt / len(teslim), 3) if teslim else "",
            "enerji_mj_mesaj": ""}


def _is(gorev):
    deney, no, kosul, protokol, tekrar, adet = gorev
    k = kosu(protokol, kosul, adet, tohum=f"{deney}-{no}-{tekrar}")
    dagilim = None
    if deney == "zor":
        v = k.teslim if protokol in ONAYSIZ else k.onay
        dagilim = (protokol, [round(x, 2) for x in v.values()])
    return ozet(deney, protokol, kosul, tekrar, k), dagilim


def main():
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--tekrar", type=int, default=10)
    a.add_argument("--mesaj", type=int, default=1500)
    a.add_argument("--cikti", type=Path, default=Path("sonuclar"))
    a.add_argument("--islemci", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    a = a.parse_args()
    a.cikti.mkdir(parents=True, exist_ok=True)
    isler = [(d, no, ks, p, t, a.mesaj) for no, (d, ks) in enumerate(kosullar())
             for p in PROTOKOLLER for t in range(1, a.tekrar + 1)]
    bas = time.time()
    with Pool(a.islemci) as havuz:
        sonuc = havuz.map(_is, isler, chunksize=4)

    with open(a.cikti / "simulasyon.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, SUTUNLAR)
        w.writeheader()
        w.writerows(s for s, _ in sonuc)

    # Kötü bağlantıdaki dağılım: tekrarlar birleştirilir, yüzdelikler saklanır.
    havuzlar = {}
    for _, d in sonuc:
        if d:
            havuzlar.setdefault(d[0], []).extend(d[1])
    with open(a.cikti / "simulasyon_dagilim.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["protokol", "yuzdelik", "islem_ms"])
        for p, v in havuzlar.items():
            for q in range(1, 100):
                w.writerow([p, q, round(float(np.percentile(v, q)), 2)])
    print(f"{len(isler)} koşu, {len(isler) * a.mesaj:,} mesaj, {time.time() - bas:.0f} s")


if __name__ == "__main__":
    main()
