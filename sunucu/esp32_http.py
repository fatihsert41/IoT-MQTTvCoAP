"""LAN üzerindeki ESP32 istekleri için yönlendirmesiz HTTP istemcisi."""

from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener


class YonlendirmeYok(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


ESP32_HTTP = build_opener(ProxyHandler({}), YonlendirmeYok())
