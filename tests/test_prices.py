
import pytest

from pycriptocoin_bot.market.prices import (
    format_number,
    resolve_symbol,
)


@pytest.mark.parametrize(
    ("asset_name", "expected_symbol"),
    [
        ("bitcoin", "BTCUSDT"),
        ("btc", "BTCUSDT"),
        ("ethereum", "ETHUSDT"),
        ("eth", "ETHUSDT"),
        ("solana", "SOLUSDT"),
        ("sol", "SOLUSDT"),
    ],
)
def test_resolve_symbol(asset_name, expected_symbol):
    assert resolve_symbol(asset_name) == expected_symbol


def test_resolve_symbol_unknown():
    assert resolve_symbol("moeda_inexistente") is None


def test_format_number():
    assert format_number(123456.78) == "123.456,78"
