import asyncio

import httpx
import pytest

from pycriptocoin_bot.infrastructure.binance.catalog import BinanceSymbolCatalog
from pycriptocoin_bot.infrastructure.binance.prices import BinanceAPIError


def run(coroutine):
    return asyncio.run(coroutine)


def exchange_info(*symbols):
    return {
        "symbols": [
            {
                "symbol": symbol,
                "baseAsset": base_asset,
                "quoteAsset": quote_asset,
                "status": status,
                "isSpotTradingAllowed": spot_allowed,
            }
            for (
                symbol,
                base_asset,
                quote_asset,
                status,
                spot_allowed,
            ) in symbols
        ]
    }


def make_catalog(payload, refresh_seconds=3600):
    async def handler(request):
        return httpx.Response(200, json=payload, request=request)

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    )

    catalog = BinanceSymbolCatalog(
        base_url="https://catalog.test",
        client=client,
        refresh_seconds=refresh_seconds,
    )
    return catalog, client


def test_catalog_keeps_only_trading_spot_symbols():
    payload = exchange_info(
        ("BTCUSDT", "BTC", "USDT", "TRADING", True),
        ("ETHBTC", "ETH", "BTC", "TRADING", True),
        ("OLDUSDT", "OLD", "USDT", "BREAK", True),
        ("FUTUREUSDT", "FUTURE", "USDT", "TRADING", False),
    )

    async def scenario():
        catalog, client = make_catalog(payload)
        try:
            symbols = await catalog.get_symbols()
            return {item.symbol for item in symbols}
        finally:
            await client.aclose()

    assert run(scenario()) == {"BTCUSDT", "ETHBTC"}


def test_resolve_accepts_known_asset_name_and_ticker():
    payload = exchange_info(
        ("BTCUSDT", "BTC", "USDT", "TRADING", True),
        ("ETHUSDT", "ETH", "USDT", "TRADING", True),
    )

    async def scenario():
        catalog, client = make_catalog(payload)
        try:
            by_name = await catalog.resolve("bitcoin")
            by_ticker = await catalog.resolve("ETH")
            return by_name, by_ticker
        finally:
            await client.aclose()

    bitcoin, ethereum = run(scenario())

    assert bitcoin.symbol == "BTCUSDT"
    assert bitcoin.asset_name == "Bitcoin"
    assert ethereum.symbol == "ETHUSDT"


def test_resolve_prefers_usdt_when_only_base_asset_is_provided():
    payload = exchange_info(
        ("LTCBTC", "LTC", "BTC", "TRADING", True),
        ("LTCUSDC", "LTC", "USDC", "TRADING", True),
        ("LTCUSDT", "LTC", "USDT", "TRADING", True),
    )

    async def scenario():
        catalog, client = make_catalog(payload)
        try:
            return await catalog.resolve("LTC")
        finally:
            await client.aclose()

    result = run(scenario())

    assert result.symbol == "LTCUSDT"
    assert result.quote_asset == "USDT"


def test_resolve_accepts_an_explicit_pair_in_slash_notation():
    payload = exchange_info(
        ("ETHBTC", "ETH", "BTC", "TRADING", True),
        ("ETHUSDT", "ETH", "USDT", "TRADING", True),
    )

    async def scenario():
        catalog, client = make_catalog(payload)
        try:
            return await catalog.resolve("eth/btc")
        finally:
            await client.aclose()

    result = run(scenario())

    assert result.symbol == "ETHBTC"
    assert result.quote_asset == "BTC"


def test_resolve_returns_none_for_unknown_or_inactive_assets():
    payload = exchange_info(
        ("BTCUSDT", "BTC", "USDT", "TRADING", True),
        ("OLDUSDT", "OLD", "USDT", "BREAK", True),
    )

    async def scenario():
        catalog, client = make_catalog(payload)
        try:
            return (
                await catalog.resolve("UNKNOWN"),
                await catalog.resolve("OLD"),
            )
        finally:
            await client.aclose()

    unknown, inactive = run(scenario())

    assert unknown is None
    assert inactive is None


def test_search_returns_all_pairs_for_the_requested_base_asset():
    payload = exchange_info(
        ("LINKBTC", "LINK", "BTC", "TRADING", True),
        ("LINKUSDT", "LINK", "USDT", "TRADING", True),
        ("LTCUSDT", "LTC", "USDT", "TRADING", True),
    )

    async def scenario():
        catalog, client = make_catalog(payload)
        try:
            return await catalog.search("link")
        finally:
            await client.aclose()

    results = run(scenario())

    assert {item.symbol for item in results} == {
        "LINKBTC",
        "LINKUSDT",
    }
    assert len(results) == 2


def test_search_returns_an_exact_pair_without_unrelated_matches():
    payload = exchange_info(
        ("ETHBTC", "ETH", "BTC", "TRADING", True),
        ("ETHUSDT", "ETH", "USDT", "TRADING", True),
        ("BTCUSDT", "BTC", "USDT", "TRADING", True),
    )

    async def scenario():
        catalog, client = make_catalog(payload)
        try:
            return await catalog.search("ETHBTC")
        finally:
            await client.aclose()

    results = run(scenario())

    assert [item.symbol for item in results] == ["ETHBTC"]


def test_catalog_uses_cache_until_refresh_interval_expires(monkeypatch):
    clock = [100.0]
    calls = 0
    payload = exchange_info(
        ("BTCUSDT", "BTC", "USDT", "TRADING", True),
    )

    monkeypatch.setattr(
        "pycriptocoin_bot.infrastructure.binance.catalog.time.monotonic",
        lambda: clock[0],
    )

    async def handler(request):
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=payload, request=request)

    async def scenario():
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )
        catalog = BinanceSymbolCatalog(
            base_url="https://cache.test",
            client=client,
            refresh_seconds=10,
        )

        try:
            await catalog.get_symbols()
            await catalog.get_symbols()
            clock[0] = 111.0
            await catalog.get_symbols()
        finally:
            await client.aclose()

    run(scenario())

    assert calls == 2


def test_catalog_rejects_invalid_exchange_info_response():
    async def handler(request):
        return httpx.Response(200, json={"unexpected": []}, request=request)

    async def scenario():
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )
        catalog = BinanceSymbolCatalog(
            base_url="https://invalid.test",
            client=client,
        )

        try:
            with pytest.raises(BinanceAPIError, match="lista de símbolos"):
                await catalog.get_symbols()
        finally:
            await client.aclose()

    run(scenario())


def test_catalog_wraps_http_errors_as_binance_api_errors():
    async def handler(request):
        return httpx.Response(503, request=request)

    async def scenario():
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler)
        )
        catalog = BinanceSymbolCatalog(
            base_url="https://error.test",
            client=client,
        )

        try:
            with pytest.raises(BinanceAPIError, match="catálogo Spot"):
                await catalog.get_symbols()
        finally:
            await client.aclose()

    run(scenario())
