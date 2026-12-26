"""ESP32 olmadan sunucu tarafını sınar. WSL'de root olarak çalışır.

Her koşu kendi yalıtılmış ağında, birbirinden bağımsız ve aynı anda çalışır.
Sonuçlar ESP32 ölçümü değildir ve sonuclar/ klasörüne yazılmaz.

Kullanım: python -m sunucu.dene [--mesaj 300] [--aralik 100]
"""
import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .olcum import Olcum

SUNUCU, ISTEMCI = "10.33.0.1", "10.33.0.2"


def sh(*k):
    subprocess.run([str(x) for x in k], check=True)


def kosu(gorev):
    protokol, kayip, adet, aralik, klasor = gorev
    ns = [f"o33-{protokol}-{kayip}-{y}" for y in ("s", "i")]
    try:
        for n in ns:
            sh("ip", "netns", "add", n)
            sh("ip", "-n", n, "link", "set", "lo", "up")
        sh("ip", "-n", ns[0], "link", "add", "veth0", "type", "veth", "peer", "name", "veth0",
           "netns", ns[1])
        for n, adres in zip(ns, (SUNUCU, ISTEMCI)):
            sh("ip", "-n", n, "addr", "add", f"{adres}/24", "dev", "veth0")
            sh("ip", "-n", n, "link", "set", "veth0", "up")
        with Olcum("veth0", kayip, Path(klasor) / f"{protokol}-{kayip}", ns=ns[0]) as o:
            c = subprocess.run(["ip", "netns", "exec", ns[1], sys.executable, "-m",
                                "sunucu.gonderici", protokol, SUNUCU, str(adet), str(aralik)],
                               capture_output=True, text=True, timeout=adet * aralik / 1000 + 90)
            if c.returncode:
                raise RuntimeError(c.stderr)
    finally:
        for n in ns:
            subprocess.run(["ip", "netns", "del", n], check=False, capture_output=True)
    onay = list(json.loads(c.stdout).values())
    s = o.sonuc
    teslim = len(s["varis"][protokol])
    dusen = sum(y["dusen"] for y in s["netem"].values())
    toplam = dusen + sum(y["gecen"] for y in s["netem"].values())
    return {"protokol": protokol, "kayip": kayip, "teslim": teslim, "onay": len(onay),
            "p50": np.percentile(onay, 50), "p95": np.percentile(onay, 95),
            "bayt": s["trafik"][protokol]["bayt"] / teslim,
            "sayilan": s["trafik"][protokol]["paket"], "dusen": dusen, "toplam": toplam}


def main():
    a = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--mesaj", type=int, default=300)
    a.add_argument("--aralik", type=float, default=100)
    a = a.parse_args()
    with tempfile.TemporaryDirectory() as k:
        Path(k).chmod(0o755)
        isler = [(p, x, a.mesaj, a.aralik, k) for x in (0, 20) for p in ("mqtt", "coap")]
        with ThreadPoolExecutor(4) as havuz:
            sonuc = list(havuz.map(kosu, isler))
    print("protokol kayıp teslim onay   p50 ms   p95 ms  bayt/mesaj  paket  netem'in düşürdüğü")
    for s in sonuc:
        print(f"{s['protokol']:8} %{s['kayip']:<3} {s['teslim']:5} {s['onay']:5} {s['p50']:8.1f} "
              f"{s['p95']:8.1f} {s['bayt']:9.0f} {s['sayilan']:8}  "
              f"{s['dusen']}/{s['toplam']} = %{100 * s['dusen'] / s['toplam']:.1f}")


if __name__ == "__main__":
    main()
