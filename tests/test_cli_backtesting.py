import argparse
import json
from datetime import date
from decimal import Decimal

import pytest

from pycriptocoin_bot.features.backtesting.models import (
    BacktestObservation,
    BacktestResult,
)
from pycriptocoin_bot.interfaces.cli.backtesting import (
    _date_range_to_milliseconds,
    export_backtest_files,
    parse_iso_date,
)


def test_parse_iso_date_accepts_a_calendar_date():
    assert parse_iso_date("2025-01-31") == date(2025, 1, 31)


@pytest.mark.parametrize("value", ["2025-1-1", "31/01/2025", "invalid"])
def test_parse_iso_date_rejects_non_iso_values(value):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_iso_date(value)


def test_date_range_includes_the_entire_end_date():
    start_ms, end_ms = _date_range_to_milliseconds(
        date(2025, 1, 1),
        date(2025, 1, 1),
    )

    assert end_ms - start_ms == 86_400_000 - 1


def test_export_backtest_files_writes_csv_and_json(tmp_path):
    result = BacktestResult(
        symbol="BTCUSDT",
        start_time_ms=1_735_689_600_000,
        end_time_ms=1_735_689_600_000,
        evaluation_count=1,
        insufficient_data_count=0,
        observations=(
            BacktestObservation(
                evaluated_at_ms=1_735_689_600_000,
                close_price=Decimal("100"),
                classification_code="bullish",
                classification_score=Decimal("0.5"),
                forward_returns_percent={
                    "1h": Decimal("1.25"),
                    "4h": None,
                    "24h": None,
                },
            ),
        ),
    )

    csv_path, json_path = export_backtest_files(
        result,
        tmp_path,
    )

    assert csv_path.is_file()
    assert json_path.is_file()

    content = csv_path.read_text(encoding="utf-8-sig")
    assert "bullish" in content
    assert "1.25" in content

    document = json.loads(json_path.read_text(encoding="utf-8"))
    assert document["methodology"]["evaluation_timeframe"] == "1h"
    assert document["result"]["valid_classifications"] == 1
    assert document["result"]["overall_by_horizon"]["1h"]["mean_return_percent"] == "1.25"
