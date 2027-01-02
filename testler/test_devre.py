"""Panelde çizilen devrenin elektriksel olarak istenen devre olduğunu denetler."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
WEB = KOK / "dashboard/web"
D = json.loads((WEB / "devre.json").read_text(encoding="utf-8"))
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


def test_rapor_komutlari_donanim_belgesindekiyle_ayni():
    donanim = (KOK / "hardware/README.md").read_text(encoding="utf-8")
    rapor = (WEB / "rapor.html").read_text(encoding="utf-8")
    komutlar = [s for s in donanim.splitlines() if s.startswith(".\\.venv\\Scripts\\python.exe")]
    assert len(komutlar) == 2
    assert all(f"<code>{s}</code>" in rapor for s in komutlar)


@pytest.mark.skipif(not shutil.which("node"), reason="Node yok")
def test_raporda_cizimler_ve_tablo_ortak_veriden_gelir():
    betik = """
        import {readFileSync} from 'node:fs';
        import {raporBolumleri} from './dashboard/web/rapor.js';
        const V = JSON.parse(readFileSync('./dashboard/web/devre.json', 'utf8'));
        V.baglantilar.vcc.ad[0] = 'Test ucu';
        process.stdout.write(raporBolumleri(V));
    """
    r = subprocess.run(["node", "--input-type=module", "-e", betik],
                       cwd=KOK, capture_output=True, text=True, encoding="utf-8", check=True)
    assert r.stdout.count("<svg ") == 4
    assert r.stdout.count("<td>Test ucu</td>") == 2
    assert r.stdout.count("<title>1. Test ucu ile INA219 VCC</title>") == 4
    assert r.stdout.count("<tr>") == 2 + sum(len(k["baglantilar"]) for k in D["kurulumlar"].values())
