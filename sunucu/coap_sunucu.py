"""s/env/t yoluna gelen CoAP isteklerini yazar: zaman, sekme, veri. WSL'de çalışır."""
import asyncio
import sys
import time

import aiocoap
from aiocoap import resource

YOL = ("s", "env", "t")


class Sensor(resource.Resource):
    def __init__(self, dosya):
        super().__init__()
        self.dosya = dosya

    async def render_post(self, istek):
        self.dosya.write(f"{time.time():.6f}\t{istek.payload.decode()}\n")
        return aiocoap.Message(code=aiocoap.CHANGED)


async def main(yol):
    with open(yol, "w", encoding="utf-8", buffering=1) as f:
        site = resource.Site()
        site.add_resource(YOL, Sensor(f))
        await aiocoap.Context.create_server_context(site, bind=("0.0.0.0", 5683))
        print("HAZIR", flush=True)
        await asyncio.get_running_loop().create_future()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
