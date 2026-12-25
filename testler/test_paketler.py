import json

import pytest

from simulasyon import paketler as p


@pytest.mark.parametrize("boyut", [32, 33, 64, 128, 1024])
def test_veri_tam_boyutta_gecerli_json(boyut):
    v = p.veri(boyut, 1499)
    assert len(v) == boyut
    assert json.loads(v)["s"] == 1499


def test_mqtt_bilinen_baytlar():
    assert p.mqtt_connect("a").hex() == "100d00044d5154540402003c000161"
    assert p.mqtt_publish(b"hi", 0, konu="t").hex() == "30050001746869"
    assert p.mqtt_publish(b"hi", 1, 10, "t").hex() == "3207000174000a6869"
    assert p.mqtt_onay("PUBREL", 10).hex() == "6202000a"


def test_mqtt_uzunlugu_iki_bayta_tasar():
    assert p.mqtt_publish(b"x" * 125, 0, konu="t")[1:3] == b"\x80\x01"


def test_coap_bilinen_baytlar():
    assert p.coap_post(b"hi", True, 1, b"", "a/b").hex() == "40020001b1610162ff6869"
    assert p.coap_post(b"hi", False, 1, b"", "a").hex() == "50020001b161ff6869"
    assert p.coap_onay(1, b"").hex() == "60440001"
