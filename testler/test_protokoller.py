import numpy as np
import pytest

from simulasyon.protokoller import PROTOKOLLER, Kosul, kosu

BAGLANTI = 6 * 40 + 20 + 4  # TCP kurulumu, CONNECT, CONNACK


@pytest.mark.parametrize("protokol,mesaj_bayt,kurulum", [
    ("COAP_NON", 28 + 143, 0),
    ("COAP_CON_AYARLI", 28 + 143 + 28 + 6, 0),
    ("COAP_CON_RFC", 28 + 143 + 28 + 6, 0),
    ("MQTT_QOS0", 40 + 140 + 40, BAGLANTI),
    ("MQTT_QOS1", 40 + 142 + 44 + 40, BAGLANTI),
    ("MQTT_QOS2", 40 + 142 + 44 * 3 + 40, BAGLANTI),
])
def test_kayipsiz_agda_bayt_elle_hesaplananla_ayni(protokol, mesaj_bayt, kurulum):
    k = kosu(protokol, Kosul(), 200, 1)
    assert len(k.teslim) == 200
    assert k.bayt == 200 * mesaj_bayt + kurulum


def test_kayipsiz_gecikme_formule_uyar():
    k = kosu("COAP_CON_AYARLI", Kosul(), 2000, 1)
    # istek ve onayın hatta yazılması + RTT
    assert np.median(list(k.onay.values())) == pytest.approx(171 * 8 / 250 + 34 * 8 / 250 + 40, abs=0.5)


def test_coap_teslim_orani_olasilikla_uyusur():
    n, kayip = 20_000, 0.25
    non = kosu("COAP_NON", Kosul(kayip_yuzde=25), n, 3)
    con = kosu("COAP_CON_AYARLI", Kosul(kayip_yuzde=25), n, 3)
    assert len(non.teslim) / n == pytest.approx(1 - kayip, abs=0.01)
    assert len(con.teslim) / n == pytest.approx(1 - kayip**5, abs=0.002)
    assert len(con.onay) / n == pytest.approx(1 - (1 - (1 - kayip) ** 2) ** 5, abs=0.005)


@pytest.mark.parametrize("protokol", ["MQTT_QOS0", "MQTT_QOS1", "MQTT_QOS2"])
def test_mqtt_kayipta_hepsini_sirayla_teslim_eder(protokol):
    k = kosu(protokol, Kosul(kayip_yuzde=20), 2000, 5)
    assert list(k.teslim) == list(range(2000))
    if protokol != "MQTT_QOS0":
        assert len(k.onay) == 2000


@pytest.mark.parametrize("protokol", PROTOKOLLER)
def test_ayni_tohum_ayni_sonuc(protokol):
    ks = Kosul(kayip_yuzde=10)
    assert kosu(protokol, ks, 300, 7) == kosu(protokol, ks, 300, 7)
    assert kosu(protokol, ks, 300, 7) != kosu(protokol, ks, 300, 8)


def test_rfc_ayari_yalnizca_kayipta_farkli():
    a, b = (kosu(p, Kosul(), 300, 1) for p in ("COAP_CON_AYARLI", "COAP_CON_RFC"))
    assert a == b
    ks = Kosul(kayip_yuzde=20)
    a, b = (kosu(p, ks, 2000, 1) for p in ("COAP_CON_AYARLI", "COAP_CON_RFC"))
    assert np.percentile(list(b.onay.values()), 95) > 5 * np.percentile(list(a.onay.values()), 95)
