import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import httpx
import pytest

from pycriptocoin_bot.infrastructure.binance import http as market_http
from pycriptocoin_bot.infrastructure.binance.http import (
    BinanceCooldownError,
    request_json,
)


@pytest.fixture(autouse=True)
def clear_host_cooldowns(monkeypatch):
    monkeypatch.setattr(market_http, "_HOST_COOLDOWNS", {})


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
        "pycriptocoin_bot.infrastructure.binance.http.asyncio.sleep",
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
        "pycriptocoin_bot.infrastructure.binance.http.asyncio.sleep",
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
        "pycriptocoin_bot.infrastructure.binance.http.asyncio.sleep",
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


@pytest.mark.parametrize(
    ("status_code", "retry_after"),
    [
        (429, "45"),
        (418, "1200"),
    ],
)
def test_rate_limit_uses_retry_after_and_blocks_following_requests(
    status_code,
    retry_after,
):
    calls = 0
    url = "https://rate-limit.example.test/data"

    async def scenario():
        async def handler(request):
            nonlocal calls
            calls += 1
            return httpx.Response(
                status_code,
                headers={"Retry-After": retry_after},
                request=request,
            )

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            with pytest.raises(httpx.HTTPStatusError):
                await request_json(url, {}, client)

            with pytest.raises(BinanceCooldownError) as error:
                await request_json(url, {}, client)

            return error.value.retry_after_seconds

    remaining = run(scenario())

    assert calls == 1
    assert float(retry_after) - 1 <= remaining <= float(retry_after)


def test_rate_limit_without_retry_after_uses_safe_fallback():
    calls = 0
    url = "https://fallback.example.test/data"

    async def scenario():
        async def handler(request):
            nonlocal calls
            calls += 1
            return httpx.Response(418, request=request)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        ) as client:
            with pytest.raises(httpx.HTTPStatusError):
                await request_json(url, {}, client)

            with pytest.raises(BinanceCooldownError) as error:
                await request_json(url, {}, client)

            return error.value.retry_after_seconds

    remaining = run(scenario())

    assert calls == 1
    assert 119 <= remaining <= 120


def test_parse_retry_after_accepts_http_date():
    now = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    retry_at = now + timedelta(seconds=90)
    header = format_datetime(retry_at, usegmt=True)

    assert market_http._parse_retry_after(header, now=now) == 90.0


def test_cooldown_expires_and_allows_new_request(monkeypatch):
    now = 100.0
    monkeypatch.setattr(
        "pycriptocoin_bot.infrastructure.binance.http.time.monotonic",
        lambda: now,
    )
    market_http._activate_host_cooldown(
        "https://expiry.example.test/data",
        30,
    )

    with pytest.raises(BinanceCooldownError):
        market_http._check_host_cooldown(
            "https://expiry.example.test/data"
        )

    now = 131.0
    market_http._check_host_cooldown(
        "https://expiry.example.test/data"
    )
