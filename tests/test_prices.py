import pytest

from pycriptocoin_bot.market.prices import (
    format_number,
    get_asset_name,
)


@pytest.mark.parametrize(
    ("base_asset", "expected_name"),
    [
        ("BTC", "Bitcoin"),
        ("ETH", "Ethereum"),
        ("SOL", "Solana"),
        ("BNB", "BNB"),
        ("ADA", "Cardano"),
        ("XRP", "XRP"),
        ("DOGE", "Dogecoin"),
        ("LTC", "LTC"),
        ("link", "LINK"),
    ],
)
def test_get_asset_name_uses_known_names_and_ticker_fallback(
    base_asset,
    expected_name,
):
    assert get_asset_name(base_asset) == expected_name


def test_format_number():
    assert format_number(123456.78) == "123.456,78"
