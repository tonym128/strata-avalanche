#!/usr/bin/env python3
"""oc_proxy.py SOCKET: Unix socket -> the live engine on 127.0.0.1:8090. Puts the API key into each request, so the key never enters the sandbox."""
import asyncio
import re
import sys
from pathlib import Path

KEY = re.search(r'^API_KEY=["\']?([^"\'\n]+)', Path("/home/tonym/Projects/strata-avalanche/.env").read_text(), re.M).group(1)


async def pipe(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
    try:
        while b := await r.read(65536):
            w.write(b)
            await w.drain()
    except OSError:
        pass
    finally:
        w.close()


async def client(r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
    try:
        head = await r.readuntil(b"\r\n\r\n")
        lines = [x for x in head[:-4].split(b"\r\n") if not re.match(rb"(authorization|connection):", x, re.I)]
        if not re.match(rb"(GET|POST) /v1/", lines[0]):
            w.close()
            return
        ur, uw = await asyncio.open_connection("127.0.0.1", 8090)
        uw.write(b"\r\n".join([*lines, b"Authorization: Bearer " + KEY.encode(), b"Connection: close"]) + b"\r\n\r\n")
        await asyncio.gather(pipe(r, uw), pipe(ur, w))
    except (OSError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
        w.close()


async def main() -> None:
    async with await asyncio.start_unix_server(client, sys.argv[1], limit=1 << 20) as s:
        await s.serve_forever()


asyncio.run(main())
