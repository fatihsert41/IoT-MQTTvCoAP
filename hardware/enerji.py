"""Uno'nun enerji satırlarını kaydeder ve bilinen dirençle doğrular.

Kullanım:
  python -m hardware.enerji kaydet --sure 10 --cikti sifir.csv
  python -m hardware.enerji dogrula --direnc 330 --sifir sifir.csv
"""
import argparse
import csv
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
from serial.tools.list_ports import comports

UNO = ["sira", "sure_us", "gerilim_mV", "akim_uA", "en_yuksek_uA", "enerji_nJ", "ornek"]
SUTUNLAR = ["bilgisayar_s", *UNO]
KAYITLAR = Path(__file__).parent / "kayitlar"
SINIR_YUZDE = 5.0
EN_AZ_GERILIM_MV = 1000


def port_bul(portlar=None):
    usb = [p.device for p in (comports() if portlar is None else portlar) if p.vid is not None]
    if len(usb) != 1:
        raise ValueError(f"Tek USB kartı bekleniyordu, bulunan: {', '.join(usb) or 'yok'}. "
                         "Uno'yu tak veya --port ile seç")
    return usb[0]


def satir_coz(metin):
    p = metin.split(",")
    if len(p) != len(UNO):
        raise ValueError(f"Bozuk satır: {metin!r}")
    return dict(zip(UNO, map(int, p)))


def satirlar(s, sure_s, saat=time.time):
    """Kart hazır olunca `sure_s` saniyelik satırı verir. Eksik satırda durur."""
    # Port açılınca Uno yeniden başlar; önceki koşudan kalan satırlar atlanır.
    for _ in range(200):
        ham = s.readline()
        m = ham.decode("ascii", "replace").strip()
        if m == "# HAZIR enerji-1":
            break
        if m.startswith("# HATA"):
            raise RuntimeError(m)
        if not ham:  # boş satır değil, zaman aşımı
            raise RuntimeError("Uno'dan yanıt yok. uno_enerji.ino yüklü mü?")
    else:
        raise RuntimeError("Uno hazır demedi")
    gecen = 0
    beklenen = 0
    while gecen < sure_s * 1e6:
        m = s.readline().decode("ascii", "replace").strip()
        if not m or m.startswith("#"):
            raise RuntimeError(m or "Uno sustu")
        r = satir_coz(m)
        if r["sira"] != beklenen:
            raise RuntimeError(f"Satır kayboldu: {beklenen} beklenirken {r['sira']} geldi")
        beklenen += 1
        gecen += r["sure_us"]
        yield {"bilgisayar_s": round(saat(), 3), **r}


def kaydet(port, sure_s, yol):
    """Kayıt yarıda kesilirse dosya .eksik adıyla kalır, tam kayıt sanılmaz."""
    yol = Path(yol)
    if yol.exists():
        raise ValueError(f"{yol} zaten var")
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_name(yol.name + ".eksik")
    kayit = []
    with serial.Serial(port, 115200, timeout=5) as s, \
            gecici.open("w", newline="", encoding="utf-8") as f:
        s.reset_input_buffer()  # önceki koşudan kalan hata satırı bu kaydı durdurmasın
        w = csv.DictWriter(f, SUTUNLAR)
        w.writeheader()
        for r in satirlar(s, sure_s):
            w.writerow(r)
            kayit.append(r)
    gecici.replace(yol)
    return kayit


def oku(yol):
    with open(yol, newline="", encoding="utf-8") as f:
        return [{k: float(v) if k == "bilgisayar_s" else int(v) for k, v in r.items()}
                for r in csv.DictReader(f)]


def ozet(kayit):
    if not kayit:
        raise ValueError("Kayıt boş")
    sure = sum(r["sure_us"] for r in kayit)

    def ortalama(ad):
        return sum(r[ad] * r["sure_us"] for r in kayit) / sure

    enerji = sum(r["enerji_nJ"] for r in kayit) / 1e6
    return {"sure_s": sure / 1e6, "gerilim_mV": ortalama("gerilim_mV"),
            "akim_mA": ortalama("akim_uA") / 1000,
            "en_yuksek_mA": max(r["en_yuksek_uA"] for r in kayit) / 1000,
            "enerji_mJ": enerji, "guc_mW": enerji / (sure / 1e6),
            "ornek_s": sum(r["ornek"] for r in kayit) / (sure / 1e6)}


def dogrula(yuk, sifir, direnc_ohm):
    """Sıfır kayması çıkarılmış akımı gerilim / direnç ile karşılaştırır."""
    if direnc_ohm <= 0:
        raise ValueError("Direnç sıfırdan büyük olmalı")
    y, s = ozet(yuk), ozet(sifir)
    if y["gerilim_mV"] < EN_AZ_GERILIM_MV:
        raise ValueError(f"Yükte gerilim yok ({y['gerilim_mV']:.0f} mV). 5V kaynağı kontrol et")
    if s["gerilim_mV"] < EN_AZ_GERILIM_MV:
        raise ValueError("Sıfır kaydı 5V kaynak kapalıyken alınmış. Kaynak açık, yük ayrıyken yeniden al")
    beklenen = y["gerilim_mV"] / direnc_ohm
    olculen = y["akim_mA"] - s["akim_mA"]
    fark = 100 * (olculen - beklenen) / beklenen
    return {"beklenen_mA": beklenen, "olculen_mA": olculen, "sifir_mA": s["akim_mA"],
            "gerilim_mV": y["gerilim_mV"], "fark_yuzde": fark, "gecti": abs(fark) <= SINIR_YUZDE}


def akim_ipucu(d):
    """Sıfıra yakın akım sensör gürültüsüdür; ters bağlantı sanılmaz."""
    if d["olculen_mA"] < -0.5 * d["beklenen_mA"]:
        return "Akım eksi: VIN+ ile VIN- ters bağlı"
    if abs(d["olculen_mA"]) < 0.1 * d["beklenen_mA"]:
        return "Akım yok: direnç bağlı mı?"
    return ""


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = a.add_subparsers(dest="komut", required=True)
    for ad in ("kaydet", "dogrula"):
        k = alt.add_parser(ad)
        k.add_argument("--port")
        k.add_argument("--sure", type=float, default=10, help="saniye")
        k.add_argument("--cikti", type=Path)
        if ad == "dogrula":
            k.add_argument("--direnc", type=float, required=True, help="multimetreyle ölçülen ohm")
            k.add_argument("--sifir", type=Path, required=True, help="yük bağlı değilken alınan kayıt")
    a = a.parse_args(argv)
    try:
        sifir = oku(a.sifir) if a.komut == "dogrula" else None
        yol = a.cikti or KAYITLAR / f"{a.komut}_{datetime.now():%Y%m%d_%H%M%S}.csv"
        kayit = kaydet(a.port or port_bul(), a.sure, yol)
        o = ozet(kayit)
        print(f"{yol}\n{o['sure_s']:.1f} s, saniyede {o['ornek_s']:.0f} örnek\n"
              f"{o['gerilim_mV']:.0f} mV, {o['akim_mA']:.2f} mA (en yüksek "
              f"{o['en_yuksek_mA']:.1f}), {o['guc_mW']:.1f} mW, {o['enerji_mJ']:.1f} mJ")
        if sifir is None:
            return 0
        d = dogrula(kayit, sifir, a.direnc)
        print(f"Beklenen {d['beklenen_mA']:.2f} mA, ölçülen {d['olculen_mA']:.2f} mA "
              f"(sıfır kayması {d['sifir_mA']:.2f} çıkarıldı), fark %{d['fark_yuzde']:+.1f}: "
              + ("GEÇTİ" if d["gecti"] else "KALDI"))
        if ipucu := akim_ipucu(d):
            print(ipucu)
        return 0 if d["gecti"] else 1
    except (ValueError, RuntimeError, OSError) as hata:
        print(f"Hata: {hata}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
