import asyncio

import httpx
import pytest

from pycriptocoin_bot.market.http import request_json


def run(coro):
    return asyncio.run(coro)


def test_request_json_returns_decoded_response():
    async def scenario():
        async def handler(request):
            return httpx.Response(200, json={"price": "123.45"})

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            return await request_json(
                "https://example.test/ticker",
                {"symbol": "BTCUSDT"},
                client,
            )

    assert run(scenario()) == {"price": "123.45"}


def test_request_json_retries_temporary_server_error(monkeypatch):
    calls = 0
    delays = []

    async def fake_sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(
        "pycriptocoin_bot.market.http.asyncio.sleep",
        fake_sleep,
    )

    async def scenario():
        async def handler(request):
            nonlocal calls
            calls += 1
            if calls < 3:
                return httpx.Response(503, request=request)
            return httpx.Response(200, json={"ok": True}, request=request)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            return await request_json(
                "https://example.test/data",
                {},
                client,
            )

    assert run(scenario()) == {"ok": True}
    assert calls == 3
    assert delays == [1.0, 2.0]


def test_request_json_does_not_retry_permanent_client_error(monkeypatch):
    calls = 0

    async def fake_sleep(delay):
        pytest.fail("Não deveria repetir erro HTTP permanente.")

    monkeypatch.setattr(
        "pycriptocoin_bot.market.http.asyncio.sleep",
        fake_sleep,
    )

    async def scenario():
        async def handler(request):
            nonlocal calls
            calls += 1
            return httpx.Response(400, request=request)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            with pytest.raises(httpx.HTTPStatusError):
                await request_json(
                    "https://example.test/data",
                    {},
                    client,
                )

    run(scenario())
    assert calls == 1


def test_request_json_retries_network_error(monkeypatch):
    calls = 0
    delays = []

    async def fake_sleep(delay):
        delays.append(delay)

    monkeypatch.setattr(
        "pycriptocoin_bot.market.http.asyncio.sleep",
        fake_sleep,
    )

    async def scenario():
        async def handler(request):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise httpx.ConnectError("conexão indisponível")
            return httpx.Response(200, json={"ok": True}, request=request)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            return await request_json(
                "https://example.test/data",
                {},
                client,
            )

    assert run(scenario()) == {"ok": True}
    assert calls == 2
    assert delays == [1.0]
