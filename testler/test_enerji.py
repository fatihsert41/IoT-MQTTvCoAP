"""Kart olmadan: sahte seri port ile kayıt, özet ve direnç doğrulaması."""
from types import SimpleNamespace

import pytest

from hardware import enerji as e


class Port:
    def __init__(self, *satir):
        self.satir = [s.encode() + b"\r\n" for s in satir]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def reset_input_buffer(self):
        pass

    def readline(self):
        return self.satir.pop(0) if self.satir else b""


def satir(sira, akim_uA=15000, gerilim_mV=5000):
    return f"{sira},100000,{gerilim_mV},{akim_uA},{akim_uA + 500},{gerilim_mV * akim_uA // 10},94"


def kayit(akim_uA, gerilim_mV=5000):
    return [e.satir_coz(satir(i, akim_uA, gerilim_mV)) for i in range(10)]


HAZIR = "# HAZIR enerji-1"


def test_eski_satirlar_atlanir_ve_sure_dolunca_durur():
    r = list(e.satirlar(Port("7,1000", satir(41), HAZIR, *(satir(i) for i in range(9))), 0.5))
    assert [x["sira"] for x in r] == [0, 1, 2, 3, 4]


def test_hazirdan_once_bos_satir_kaydi_durdurmaz():
    assert len(list(e.satirlar(Port("", HAZIR, satir(0)), 0.1))) == 1


def test_eski_hata_satiri_yeni_kaydi_durdurmaz(tmp_path, monkeypatch):
    p = Port("# HATA I2C")
    p.reset_input_buffer = lambda: setattr(p, "satir", Port(HAZIR, satir(0)).satir)
    monkeypatch.setattr(e.serial, "Serial", lambda *a, **k: p)
    assert len(e.kaydet("X", 0.1, tmp_path / "a.csv")) == 1


@pytest.mark.parametrize("gelen", [
    (), ("# HATA INA219 bulunamadi",), (HAZIR, satir(0)),
    (HAZIR, satir(0), satir(2)), (HAZIR, satir(0), "# HATA I2C"), (HAZIR, satir(0), HAZIR)])
def test_eksik_veya_hatali_kayit_durur(gelen):
    with pytest.raises(RuntimeError):
        list(e.satirlar(Port(*gelen), 0.5))


def test_yarim_kayit_tam_sanilmaz(tmp_path, monkeypatch):
    monkeypatch.setattr(e.serial, "Serial", lambda *a, **k: Port(HAZIR, satir(0)))
    with pytest.raises(RuntimeError):
        e.kaydet("X", 1, tmp_path / "a.csv")
    assert [p.name for p in tmp_path.iterdir()] == ["a.csv.eksik"]


def test_kayit_dosyadan_ayni_okunur(tmp_path, monkeypatch):
    monkeypatch.setattr(e.serial, "Serial",
                        lambda *a, **k: Port(HAZIR, *(satir(i) for i in range(10))))
    k = e.kaydet("X", 1, tmp_path / "a.csv")
    assert e.oku(tmp_path / "a.csv") == k
    with pytest.raises(ValueError):
        e.kaydet("X", 1, tmp_path / "a.csv")


def test_ozet_elle_hesapla_uyusur():
    # 5 V x 15 mA = 75 mW, 1 saniyede 75 mJ
    o = e.ozet(kayit(15000))
    assert (o["sure_s"], o["guc_mW"], o["enerji_mJ"]) == pytest.approx((1, 75, 75))
    assert o["ornek_s"] == pytest.approx(940)


def test_dogrulama():
    # 5 V / 330 ohm = 15,15 mA; 0,4 mA sıfır kayması çıkarılır
    d = e.dogrula(kayit(15552), kayit(400), 330)
    assert d["gecti"] and d["fark_yuzde"] == pytest.approx(0, abs=0.1)
    assert not e.dogrula(kayit(-15152), kayit(0), 330)["gecti"]
    assert not e.dogrula(kayit(17000), kayit(0), 330)["gecti"]
    with pytest.raises(ValueError):
        e.dogrula(kayit(0, 0), kayit(0), 330)


@pytest.mark.parametrize("akim, metin", [(-60, "direnç"), (-15152, "ters"), (15152, "")])
def test_akim_ipucu(akim, metin):
    ipucu = e.akim_ipucu(e.dogrula(kayit(akim), kayit(0), 330))
    assert metin in ipucu and bool(ipucu) == bool(metin)


def test_kaynak_kapaliyken_alinan_sifir_reddedilir():
    with pytest.raises(ValueError, match="Sıfır kaydı"):
        e.dogrula(kayit(15152), kayit(0, 0), 330)


def test_port_yalnizca_tek_usb_kartinda_secilir():
    bt = SimpleNamespace(device="COM4", vid=None)
    uno = SimpleNamespace(device="COM12", vid=0x1A86)
    assert e.port_bul([bt, uno]) == "COM12"
    for liste in ([bt], [uno, uno]):
        with pytest.raises(ValueError):
            e.port_bul(liste)
