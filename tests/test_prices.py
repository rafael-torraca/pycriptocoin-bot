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



def test_format_number_preserves_small_crypto_prices():
    from decimal import Decimal

    assert format_number(Decimal("0.0000123456")) == "0,00001235"
    assert format_number(Decimal("0.1")) == "0,10"
    assert format_number(Decimal("1")) == "1,00"


def test_format_number_marks_non_finite_values_as_unavailable():
    from decimal import Decimal

    assert format_number(Decimal("NaN")) == "Indisponível"
