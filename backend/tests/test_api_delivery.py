"""Loopback tests for Uvicorn's actual asyncio write buffer."""
import asyncio
import socket
from time import monotonic

import pytest
from starlette.responses import Response
from uvicorn import Config
from uvicorn.server import ServerState

from medequiflow import api


@pytest.mark.parametrize("ending", ["drain", "timeout", "disconnect"])
def test_cp66_loopback_delivery(ending):
    async def exercise():
        payload = b"x" * (1024 * 1024)

        async def application(scope, receive, send):
            body = payload if scope["path"] == "/api/simulate" else b"ready"
            await Response(body)(scope, receive, send)

        gate = api.ReadAdmission(application)
        config = Config(gate, lifespan="off", log_config=None, access_log=False)
        paused = asyncio.get_running_loop().create_future()
        lost = asyncio.Event()

        class ObservedProtocol(api.DeliveryProtocol):
            def connection_made(self, transport):
                transport.get_extra_info("socket").setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 16384)
                super().connection_made(transport)

            def pause_writing(self):
                super().pause_writing()
                if self.scope["path"] == "/api/simulate" and not paused.done():
                    paused.set_result((self.transport, monotonic()))

            def connection_lost(self, exc):
                super().connection_lost(exc)
                if self.scope and self.scope["path"] == "/api/simulate":
                    lost.set()

        loop = asyncio.get_running_loop()
        server = await loop.create_server(lambda: ObservedProtocol(config, ServerState(), {}),
                                          "127.0.0.1", 0)
        addr = server.sockets[0].getsockname()
        writers = []

        async def request(path):
            sock = socket.socket()
            sock.setblocking(False)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 16384)
            await loop.sock_connect(sock, addr)
            reader, writer = await asyncio.open_connection(sock=sock, limit=8192)
            writers.append(writer)
            writer.write(f"POST /api/{path} HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\n"
                         "Content-Length: 2\r\n\r\n{}".encode())
            await writer.drain()
            headers = await reader.readuntil(b"\r\n\r\n")
            return reader, writer, int(headers.split()[1])

        async with server:
            try:
                reader, writer, status = await request("simulate")
                assert status == 200
                tx, started = await paused
                # Observe the transport directly while the client is withholding reads.
                assert tx.get_write_buffer_size() > 0
                assert (await request("optimize"))[2] == 503, f"{tx.get_write_buffer_size()} bytes still queued"
                if ending == "drain":
                    assert await reader.readexactly(len(payload)) == payload
                elif ending == "disconnect":
                    writer.transport.abort()
                    await lost.wait()
                else:
                    await lost.wait()
                    assert 4.5 <= monotonic() - started < 7
                    assert len(await reader.read()) < len(payload)
                while gate.heavy:
                    await asyncio.sleep(.01)
                assert tx.get_write_buffer_size() == 0
                assert (await request("optimize"))[2] == 200
            finally:
                for writer in writers:
                    writer.transport.abort()
                await asyncio.gather(*(w.wait_closed() for w in writers), return_exceptions=True)

    async def bounded():
        async with asyncio.timeout(10):
            await exercise()
    asyncio.run(bounded())
