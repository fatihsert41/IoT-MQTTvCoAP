import json
import threading
import urllib.error
import urllib.request

import pandas as pd
import pytest

from dashboard.sunucu import SONUC, canli_kosu, guncel_veri, sunucu, veri_hazirla, veri_surumu
from dashboard.veri import SUTUNLAR, karsilastir, oku, ozetle

KOSUL = dict(veri_bayt=128, kayip_yuzde=20, rtt_ms=40, bant_kbps=250, aralik_ms=100)


def satir(**ek):
    temel = dict(kaynak="esp32", deney="kayip", protokol="MQTT_QOS1", veri_bayt=128, kayip_yuzde=20,
                 rtt_ms=40, bant_kbps=250, aralik_ms=100, tekrar=1, gonderilen=300, teslim=300,
                 onaylanan=299, teslim_p50_ms=30, teslim_p95_ms=90, islem_p50_ms=50,
                 islem_p95_ms=100, bayt_mesaj=300, enerji_mj_mesaj=None)
    return temel | ek


def yaz(yol, *satirlar):
    pd.DataFrame(satirlar, columns=SUTUNLAR).to_csv(yol, index=False)
    return yol


def test_dosya_yoksa_bos(tmp_path):
    assert oku(tmp_path / "yok.csv", "esp32").empty


@pytest.mark.parametrize("ek", [dict(kaynak="simulasyon"), dict(protokol="HTTP"), dict(teslim=301),
                                dict(teslim=-5), dict(tekrar="abc")])
def test_bozuk_veri_reddedilir(tmp_path, ek):
    with pytest.raises(ValueError):
        oku(yaz(tmp_path / "e.csv", satir(**ek)), "esp32")


def test_ozet_medyan_ve_aralik(tmp_path):
    d = oku(yaz(tmp_path / "e.csv", *(satir(tekrar=i, islem_p95_ms=v)
                                      for i, v in enumerate((100, 110, 9000), 1))), "esp32")
    r = ozetle(d, "islem_p95_ms").iloc[0]
    assert (r.deger, r.en_dusuk, r.en_yuksek, r.tekrar) == (110, 100, 9000, 3)


def test_teslim_orani_az_kaybi_gizlemez(tmp_path):
    d = oku(yaz(tmp_path / "e.csv", satir(tekrar=1), satir(tekrar=2),
                satir(tekrar=3, teslim=297)), "esp32")
    assert ozetle(d, "teslim_orani").iloc[0].deger == pytest.approx(100 * 897 / 900)


def test_karsilastirma_ayni_kosulu_esler(tmp_path):
    esp = oku(yaz(tmp_path / "e.csv", satir(islem_p95_ms=150), satir(kayip_yuzde=3)), "esp32")
    sim = oku(yaz(tmp_path / "s.csv", satir(kaynak="simulasyon"),
                  satir(kaynak="simulasyon", kayip_yuzde=0, islem_p95_ms=5),
                  satir(kaynak="simulasyon", deney="aralik", islem_p95_ms=999)), "simulasyon")
    t = karsilastir(sim, esp, "islem_p95_ms").set_index("kayip_yuzde")
    assert t.loc[20, ["simulasyon", "esp32", "fark", "fark_yuzde"]].tolist() == [100, 150, 50, 50]
    assert pd.isna(t.loc[3, "simulasyon"]) and pd.isna(t.loc[3, "fark"])


def test_olculmeyen_enerji_sifir_olmaz(tmp_path):
    d = oku(yaz(tmp_path / "e.csv", satir()), "esp32")
    assert d["enerji_mj_mesaj"].isna().all()
    assert ozetle(d, "enerji_mj_mesaj").empty


def test_panel_verisi_gercek_sonuclarla_hazirlanir():
    v = veri_hazirla()
    json.dumps(v, allow_nan=False)
    assert len(v["sim"]) == 24 * 6
    r = next(r for r in v["sim"] if r["deney"] == "kayip" and r["kayip_yuzde"] == 0
             and r["protokol"] == "COAP_NON")
    assert r["bayt_mesaj"]["deger"] == 171
    assert "enerji_mj_mesaj" not in r  # simülasyon enerji üretmez


def test_esp32_verisi_eslesir(tmp_path):
    (tmp_path / "simulasyon.csv").write_bytes((SONUC / "simulasyon.csv").read_bytes())
    yaz(tmp_path / "esp32.csv", satir(enerji_mj_mesaj=40), satir(kayip_yuzde=3))
    v = veri_hazirla(tmp_path)
    json.dumps(v, allow_nan=False)
    f = {r["kayip_yuzde"]: r for r in v["fark"] if r["olcut"] == "islem_p95_ms"}
    assert f[20]["esp32"] == 100 and f[20]["simulasyon"] > 1000
    assert f[3]["simulasyon"] is None and f[3]["fark"] is None


def test_canli_kosu_alti_ayari_dondurur():
    c = canli_kosu(KOSUL)
    assert len(c["satirlar"]) == 6 and all(len(s) == 500 for s in c["seri"].values())
    assert None in c["seri"]["COAP_NON"] and None not in c["seri"]["MQTT_QOS1"]
    assert c == canli_kosu(KOSUL) != canli_kosu(KOSUL | {"tohum": 2})


@pytest.mark.parametrize("ek", [dict(kayip_yuzde=99), dict(rtt_ms="40"), dict(aralik_ms=None),
                                dict(veri_bayt=True), dict(rtt_ms=float("nan")), dict(tohum=1.5)])
def test_canli_kosu_gecersiz_degeri_reddeder(ek):
    with pytest.raises(ValueError):
        canli_kosu(KOSUL | ek)


@pytest.fixture
def adres():
    s = sunucu(0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_port}"
    s.shutdown()
    s.server_close()


def _gonder(url, govde, tur="application/json"):
    istek = urllib.request.Request(url, govde, {"Content-Type": tur})
    try:
        with urllib.request.urlopen(istek, timeout=30) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as h:
        return h.code, json.load(h)


def test_sunucu(adres):
    for yol in ("/", "/app.js", "/grafik.js", "/stil.css", "/api/veri"):
        with urllib.request.urlopen(adres + yol, timeout=30) as r:
            assert r.status == 200
    for yol in ("/../sunucu.py", "/%2e%2e/sunucu.py"):
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(adres + yol, timeout=30)
    assert _gonder(adres + "/api/kosu", json.dumps(KOSUL).encode())[0] == 200
    assert _gonder(adres + "/api/kosu", b"bozuk")[0] == 400
    assert _gonder(adres + "/api/kosu", b"{}", "text/plain")[0] == 415
    assert _gonder(adres + "/api/kosu", b" " * 3000)[0] == 413
    with urllib.request.urlopen(adres + "/api/veri-surumu", timeout=5) as r:
        assert json.load(r) == veri_surumu(SONUC)


def test_arduino_ucu_yalnizca_json_post_kabul_eder():
    from dashboard.arduino import Arduino

    def acilamaz(*a, **k):
        pytest.fail("Seri port açılmamalı")

    with sunucu(0, arduino=Arduino(acilamaz, lambda: [])) as s:
        t = threading.Thread(target=s.serve_forever)
        t.start()
        adres = f"http://127.0.0.1:{s.server_port}/api/arduino"
        try:
            with pytest.raises(urllib.error.HTTPError) as hata:
                urllib.request.urlopen(adres, timeout=5)
            assert hata.value.code == 404
            assert _gonder(adres, b"{}", "text/plain")[0] == 415
            istek = dict(istemci="test", islem="baglan", port="COM12")
            assert _gonder(adres, json.dumps(istek).encode())[0] == 400
            assert _gonder(adres, b'{"istemci":"test","islem":"izle"}')[1]["durum"] == "kapali"
        finally:
            s.shutdown()
            t.join()


def test_surume_ekleme_degisme_ve_silme_yansir(tmp_path):
    (tmp_path / "simulasyon.csv").write_bytes((SONUC / "simulasyon.csv").read_bytes())
    once = veri_surumu(tmp_path)
    assert guncel_veri(tmp_path)["surum"] == once["surum"]
    p = yaz(tmp_path / "esp32.csv", satir())
    sonra = veri_surumu(tmp_path)
    assert sonra != once and sonra["zaman_ms"] >= once["zaman_ms"]
    assert guncel_veri(tmp_path)["esp"]
    ham = p.read_bytes()
    p.write_bytes(ham.rstrip(b"\r\n"))
    with pytest.raises(ValueError, match="tamamlanmadı"):
        guncel_veri(tmp_path)
    p.write_bytes(ham + b"esp32,kayip\n")
    with pytest.raises(ValueError, match="Eksik satır"):
        guncel_veri(tmp_path)
    p.unlink()
    assert veri_surumu(tmp_path) == once
