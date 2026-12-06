from types import SimpleNamespace

from pycriptocoin_bot.features.cryptocurrencies.service import (
    find_tracked_symbol_for_removal,
)


def make_asset(symbol: str, asset_name: str):
    return SimpleNamespace(symbol=symbol, asset_name=asset_name)


def test_find_tracked_asset_by_full_pair():
    assets = [
        make_asset("BTCUSDT", "Bitcoin"),
        make_asset("ETHUSDT", "Ethereum"),
    ]

    assert find_tracked_symbol_for_removal("BTCUSDT", assets) == (
        "BTCUSDT",
        "Bitcoin",
    )


def test_find_tracked_asset_by_known_name():
    assets = [make_asset("BTCUSDT", "Bitcoin")]

    assert find_tracked_symbol_for_removal("bitcoin", assets) == (
        "BTCUSDT",
        "Bitcoin",
    )


def test_ambiguous_base_asset_is_not_removed():
    assets = [
        make_asset("BTCUSDT", "Bitcoin"),
        make_asset("BTCFDUSD", "Bitcoin"),
    ]

    assert find_tracked_symbol_for_removal("BTC", assets) is None


def test_unknown_tracked_asset_returns_none():
    assets = [make_asset("BTCUSDT", "Bitcoin")]

    assert find_tracked_symbol_for_removal("DOGEUSDT", assets) is None
