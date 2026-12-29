"""Panelde çizilen devrenin elektriksel olarak istenen devre olduğunu denetler."""
import json
from pathlib import Path

import pytest

D = json.loads((Path(__file__).parents[1] / "dashboard/web/devre.json").read_text(encoding="utf-8"))
GND = {"uno:GND", "ina:GND", "kaynak:-"}
ORTAK = [{"uno:5V", "ina:VCC"}, {"uno:A4", "ina:SDA"}, {"uno:A5", "ina:SCL"},
         {"kaynak:+", "ina:VIN+"}]


def dugum(uc):
    """Breadboard'da aynı sütunun aynı yarısındaki delikler birbirine bağlıdır."""
    return uc if ":" in uc else ("ust" if uc[0] in "abcde" else "alt") + uc[1:]


def aglar(kurulum):
    """Birbirine bağlı uçlar. Direnç iletken değil, yük olarak ayrı tutulur."""
    kumeler = [{dugum(d), "ina:" + p} for d, p in D["ina219"].items()]
    for ad in D["kurulumlar"][kurulum]["baglantilar"]:
        uclar = D["baglantilar"][ad]["uclar"]
        if ad == "direnc":
            for i, u in enumerate(uclar):
                kumeler.append({dugum(u), f"direnc:{i}"})
        else:
            kumeler.append({dugum(u) for u in uclar})
    sonuc = []
    for k in kumeler:
        ayri = [s for s in sonuc if not s & k]
        sonuc = ayri + [k.union(*(s for s in sonuc if s & k))]
    return sorted(sorted(u for u in s if ":" in u) for s in sonuc)


@pytest.mark.parametrize("kurulum, yuk", [
    ("direnc", [{"ina:VIN-", "direnc:0"}, GND | {"direnc:1"}]),
    ("esp32", [{"ina:VIN-", "esp:VIN"}, GND | {"esp:GND"}]),
])
def test_devre_istenen_baglantilari_kurar(kurulum, yuk):
    assert aglar(kurulum) == sorted(sorted(a) for a in ORTAK + yuk)


@pytest.mark.parametrize("kurulum", D["kurulumlar"])
def test_bir_delige_tek_uc_girer(kurulum):
    delikler = [*D["ina219"], *(u for ad in D["kurulumlar"][kurulum]["baglantilar"]
                                for u in D["baglantilar"][ad]["uclar"] if ":" not in u)]
    assert len(delikler) == len(set(delikler))


@pytest.mark.parametrize("kurulum", D["kurulumlar"])
def test_kaynagin_artisi_en_son(kurulum):
    assert D["kurulumlar"][kurulum]["baglantilar"][-1] == "kaynak_arti"
