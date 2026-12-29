"""Yerel panelden kısa ESP32 sunum koşularını başlatır."""

import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path
from uuid import uuid4

from serial.tools.list_ports import comports

OZEL_AGLAR = tuple(ipaddress.ip_network(ag) for ag in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
AKTIF = {"hazirlaniyor", "olculuyor", "dogrulaniyor"}
ESP32_ADI = "esp32-o33.local"
GIZLI = Path(__file__).resolve().parents[1] / "hardware/esp32_deney/gizli.h"


def ayarlari_oku(istek):
    if not isinstance(istek, dict):
        raise ValueError("Geçersiz istek")
    try:
        adres = ipaddress.IPv4Address(istek.get("esp32", ""))
    except (ValueError, TypeError):
        raise ValueError("ESP32’nin geçerli IPv4 adresini gir.") from None
    if not any(adres in ag for ag in OZEL_AGLAR):
        raise ValueError("ESP32 yerel ağ adresi kullanılmalı.")
    port = istek.get("port", "COM13")
    if not isinstance(port, str) or not re.fullmatch(r"COM[1-9][0-9]{0,2}", port):
        raise ValueError("Uno portu COM13 biçiminde olmalı.")
    kayip = istek.get("kayip", 0)
    if type(kayip) is not int or kayip not in (0, 20):
        raise ValueError("Kayıp ayarı %0 veya %20 olmalı.")
    return adres, port, kayip


def usb_durumu(port):
    portlar = list(comports())
    uno = any(p.device.upper() == port and p.vid is not None for p in portlar)
    esp32_usb = any((p.vid, p.pid) == (0x10C4, 0xEA60) for p in portlar)
    return uno, esp32_usb


class SunumSureci:
    def __init__(self, sonuc):
        self.sonuc = Path(sonuc)
        self.kilit = threading.Lock()
        self.surec = None
        self.gunluk = None
        self.baslangic = 0

    def _adres_hatirla(self, adres):
        try:
            (self.sonuc / "esp32_adres.json").write_text(
                json.dumps({"ip": str(adres)}), encoding="utf-8")
        except OSError:
            pass

    def _hatirlanan_adres(self):
        try:
            return json.loads((self.sonuc / "esp32_adres.json").read_text(encoding="utf-8"))["ip"]
        except (OSError, ValueError, KeyError):
            return None

    def _son_durum(self):
        try:
            return json.loads((self.sonuc / "esp32_canli.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {"durum": "bekliyor"}

    def durum(self):
        with self.kilit:
            durum = self._son_durum()
            if self.surec is None:
                return durum
            yeni = durum.get("zaman_ms", 0) >= self.baslangic
            sonuc = self.surec.poll()
            if sonuc is None and not yeni:
                return {"durum": "baslatiliyor"}
            if sonuc and (not yeni or durum.get("durum") != "hata"):
                if not yeni:
                    durum = {"durum": "bekliyor"}
                son_satirlar = self.gunluk.read_text(encoding="utf-8", errors="replace").splitlines()
                mesaj = next((s.strip() for s in reversed(son_satirlar) if s.strip()), "")
                return durum | {"durum": "hata", "hata": mesaj or "Sunum koşusu başlatılamadı."}
            return durum

    def _calisiyor(self):
        onceki = self._son_durum()
        yeni = time.time_ns() // 1_000_000 - onceki.get("zaman_ms", 0) < 20_000
        return (self.surec is not None and self.surec.poll() is None) or (
            yeni and onceki.get("durum") in AKTIF
        )

    def kontrol(self, istek):
        adres, port, _ = ayarlari_oku(istek)
        with self.kilit:
            if self._calisiyor():
                raise ValueError("Koşu sürerken bağlantı kontrolü yapılmaz.")
            uno, esp32_usb = usb_durumu(port)
            bagli = esp32_yanitliyor(adres)
            if bagli:
                self._adres_hatirla(adres)
        return {"uno": uno, "esp32": bagli, "esp32_usb": esp32_usb}

    def bul(self, istek):
        if not isinstance(istek, dict):
            raise ValueError("Geçersiz istek")
        with self.kilit:
            if self._calisiyor():
                raise ValueError("Koşu sürerken ESP32 adresi aranmaz.")
            # Daha eski yazılım mDNS duyurmaz. Yalnızca aynı yapılandırılmış
            # Wi-Fi'de, daha önce doğrulanmış IP'yi saat isteğiyle yeniden sına.
            hatirlanan = self._hatirlanan_adres()
            try:
                aday = ipaddress.IPv4Address(hatirlanan)
            except (ValueError, TypeError):
                aday = None
            if (aday and any(aday in ag for ag in OZEL_AGLAR) and
                    ayni_wifi() and esp32_yanitliyor(aday)):
                return {"esp32": str(aday)}
            try:
                bulunan = [r[4][0] for r in socket.getaddrinfo(
                    ESP32_ADI, 8080, socket.AF_INET, socket.SOCK_STREAM)]
            except socket.gaierror:
                bulunan = []
            onceki = istek.get("son_adres")
            if isinstance(onceki, str) and onceki:
                bulunan.append(onceki)
            for ip in dict.fromkeys(bulunan):
                try:
                    adres = ipaddress.IPv4Address(ip)
                except ValueError:
                    continue
                if any(adres in ag for ag in OZEL_AGLAR) and esp32_tanindi(adres):
                    self._adres_hatirla(adres)
                    return {"esp32": str(adres)}
        raise ValueError("ESP32 yanıt vermedi. Adaptörü ve ortak hotspot bağlantısını kontrol edip Yenile’ye bas.")

    def baslat(self, istek):
        adres, port, kayip = ayarlari_oku(istek)
        if os.name != "nt":
            raise ValueError("Sunum koşusu bu Windows bilgisayarında çalıştırılabilir.")
        with self.kilit:
            if self._calisiyor():
                raise ValueError("Bir ESP32 koşusu zaten çalışıyor.")
            uno, esp32_usb = usb_durumu(port)
            if not uno:
                raise ValueError(f"Ölçüm Uno’su {port} üzerinde görünmüyor. USB kablosunu ve port seçimini kontrol et.")
            if esp32_usb:
                raise ValueError("ESP32 USB’ye bağlı görünüyor. Ölçüm için ESP32’yi INA219 üzerinden besle.")
            repo = self.sonuc.resolve().parent
            if self.sonuc.resolve() != Path(__file__).resolve().parents[1] / "sonuclar":
                raise ValueError("Sunum, proje sonuç klasörüyle başlatılmalı.")
            kayit = self.sonuc.resolve() / "sunum-kayitlari"
            kayit.mkdir(exist_ok=True)
            ad = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6]
            self.gunluk = kayit / f"{ad}.log"
            komut = [
                sys.executable, "-u", "-m", "sunucu.esp32_deney", str(adres), str(kayit / ad),
                "--sunum", "--port", port, "--kayip", str(kayip),
            ]
            self.baslangic = time.time_ns() // 1_000_000
            with self.gunluk.open("wb") as cikti:
                self.surec = subprocess.Popen(
                    komut, cwd=repo, stdin=subprocess.DEVNULL, stdout=cikti,
                    stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
                    env=os.environ | {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
                )
        return {"durum": "baslatiliyor"}


def esp32_tanindi(adres):
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"http://{adres}:8080/kimlik", timeout=2) as cevap:
            return cevap.read(24) == b"esp32-o33"
    except OSError:
        return False


def esp32_yanitliyor(adres):
    try:
        ayar = GIZLI.read_text(encoding="utf-8")
        anahtar = re.search(r'KONTROL_ANAHTARI\[\]\s*=\s*"([^"]+)"', ayar)
        if not anahtar:
            return False
        istek = urllib.request.Request(
            f"http://{adres}:8080/saat", headers={"X-Deney-Anahtari": anahtar[1]})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(istek, timeout=2) as cevap:
            int(cevap.read(40))
        return True
    except (OSError, ValueError):
        return False


def ayni_wifi():
    if os.name != "nt":
        return False
    try:
        ayar = GIZLI.read_text(encoding="utf-8")
        ssid = re.search(r'WIFI_ADI\[\]\s*=\s*("(?:[^"\\]|\\.)*")', ayar)
        if not ssid:
            return False
        beklenen = json.loads(ssid[1])
        cikti = subprocess.check_output(["netsh", "wlan", "show", "interfaces"],
                                         creationflags=subprocess.CREATE_NO_WINDOW, timeout=2)
        return any(
            beklenen in re.findall(r"^\s*SSID\s*:\s*(.+?)\s*$", cikti.decode(kod, "replace"), re.M)
            for kod in ("utf-8", "oem", "mbcs")
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
