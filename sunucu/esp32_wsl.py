"""WSL tarafında tek ESP32 koşusunun sunucularını ve paket kaydını yönetir."""

import argparse
import json
import time
from pathlib import Path

from .olcum import Olcum


def main():
    secenek = argparse.ArgumentParser(description=__doc__)
    secenek.add_argument("arayuz")
    secenek.add_argument("kayip", type=int, choices=(0, 20))
    secenek.add_argument("klasor", type=Path)
    a = secenek.parse_args()
    a.klasor.mkdir(parents=True, exist_ok=True)
    try:
        with Olcum(a.arayuz, a.kayip, a.klasor) as olcum:
            (a.klasor / "hazir").touch()
            son = time.monotonic() + 155
            while not (a.klasor / "bitir").exists():
                if (a.klasor / "iptal").exists() or time.monotonic() > son:
                    raise RuntimeError("Denetleyici koşuyu tamamlamadı")
                time.sleep(0.1)
        gecici = a.klasor / "sunucu.json.tmp"
        gecici.write_text(json.dumps(olcum.sonuc), encoding="utf-8")
        gecici.replace(a.klasor / "sunucu.json")
    except Exception as hata:
        (a.klasor / "wsl_hata.txt").write_text(str(hata), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
