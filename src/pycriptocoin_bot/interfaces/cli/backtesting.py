import argparse
import asyncio
import csv
import json
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx

from pycriptocoin_bot.core.config import (
    PROJECT_ROOT,
    load_settings,
)
from pycriptocoin_bot.features.analysis.classification import (
    CLASSIFICATION_LABELS,
)
from pycriptocoin_bot.features.backtesting.models import BacktestResult
from pycriptocoin_bot.features.backtesting.service import (
    HORIZON_HOURS,
    run_backtest,
    summarize_backtest,
)


def parse_iso_date(value: str) -> date:
    """Converte uma data ISO (AAAA-MM-DD) sem assumir fuso local."""

    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "Use uma data no formato AAAA-MM-DD."
        ) from error

    if parsed.isoformat() != value:
        raise argparse.ArgumentTypeError(
            "Use uma data no formato AAAA-MM-DD."
        )

    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pycriptocoin-backtest",
        description=(
            "Avalia historicamente as classificações do PyCriptoCoinBot "
            "usando candles públicos da Binance Spot."
        ),
    )
    parser.add_argument(
        "--symbol",
        required=True,
        help="Par Spot da Binance, por exemplo BTCUSDT.",
    )
    parser.add_argument(
        "--start",
        required=True,
        type=parse_iso_date,
        help="Primeiro dia do período, inclusive, em UTC (AAAA-MM-DD).",
    )
    parser.add_argument(
        "--end",
        required=True,
        type=parse_iso_date,
        help="Último dia do período, inclusive, em UTC (AAAA-MM-DD).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("backtests/results"),
        help="Diretório dos arquivos CSV e JSON (padrão: backtests/results).",
    )
    return parser


def _date_range_to_milliseconds(
    start_date: date,
    end_date: date,
) -> tuple[int, int]:
    if start_date > end_date:
        raise ValueError("A data inicial não pode ser posterior à data final.")

    start_datetime = datetime.combine(
        start_date,
        time.min,
        tzinfo=timezone.utc,
    )
    end_exclusive = datetime.combine(
        end_date + timedelta(days=1),
        time.min,
        tzinfo=timezone.utc,
    )

    start_time_ms = int(start_datetime.timestamp() * 1000)
    end_time_ms = int(end_exclusive.timestamp() * 1000) - 1

    return start_time_ms, end_time_ms


def _json_compatible(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, dict):
        return {
            str(key): _json_compatible(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [_json_compatible(item) for item in value]

    return value


def _timestamp_to_iso(timestamp_ms: int) -> str:
    return datetime.fromtimestamp(
        timestamp_ms / 1000,
        tz=timezone.utc,
    ).isoformat(timespec="milliseconds")


def export_backtest_files(
    result: BacktestResult,
    output_dir: Path,
) -> tuple[Path, Path]:
    """Salva as observações em CSV e as métricas em JSON."""

    output_dir.mkdir(parents=True, exist_ok=True)

    file_stem = (
        f"{result.symbol.lower()}_"
        f"{datetime.fromtimestamp(result.start_time_ms / 1000, timezone.utc):%Y-%m-%d}_"
        f"{datetime.fromtimestamp(result.end_time_ms / 1000, timezone.utc):%Y-%m-%d}"
    )
    csv_path = output_dir / f"{file_stem}.csv"
    json_path = output_dir / f"{file_stem}.json"

    fieldnames = [
        "evaluated_at_utc",
        "close_price",
        "classification_code",
        "classification_label",
        "classification_score",
        *[
            f"forward_return_{horizon}_percent"
            for horizon in (f"{hours}h" for hours in HORIZON_HOURS)
        ],
    ]

    with csv_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )
        writer.writeheader()

        for observation in result.observations:
            row = {
                "evaluated_at_utc": _timestamp_to_iso(
                    observation.evaluated_at_ms
                ),
                "close_price": str(observation.close_price),
                "classification_code": observation.classification_code,
                "classification_label": CLASSIFICATION_LABELS.get(
                    observation.classification_code,
                    observation.classification_code,
                ),
                "classification_score": str(
                    observation.classification_score
                ),
            }

            for hours in HORIZON_HOURS:
                horizon = f"{hours}h"
                value = observation.forward_returns_percent[horizon]
                row[f"forward_return_{horizon}_percent"] = (
                    "" if value is None else str(value)
                )

            writer.writerow(row)

    summary = summarize_backtest(result)
    document = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "evaluation_timeframe": "1h",
            "analysis_timeframes": ["1d", "4h", "1h", "15m"],
            "future_horizons_hours": list(HORIZON_HOURS),
            "return_calculation": (
                "Do fechamento do candle de 1h avaliado até o fechamento "
                "exatamente 1, 4 ou 24 horas depois."
            ),
            "directional_accuracy_includes": [
                "strong_bullish",
                "bullish",
                "strong_bearish",
                "bearish",
            ],
            "directional_accuracy_excludes": [
                "early_recovery",
                "correction",
                "sideways",
            ],
            "is_trade_simulation": False,
            "fees_or_slippage_included": False,
            "hourly_observations_overlap": True,
        },
        "result": summary,
    }

    json_path.write_text(
        json.dumps(
            _json_compatible(document),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return csv_path, json_path


def _format_percent(value: Decimal | None) -> str:
    if value is None:
        return "—"

    return f"{value:.2f}%"


def print_backtest_summary(
    result: BacktestResult,
    summary: dict[str, Any],
    csv_path: Path,
    json_path: Path,
) -> None:
    print()
    print(f"BACKTESTING — {result.symbol}")
    print("=" * 58)
    print(
        "Avaliações horárias: "
        f"{result.evaluation_count}"
    )
    print(
        "Classificações disponíveis: "
        f"{len(result.observations)}"
    )
    print(
        "Avaliações sem dados suficientes: "
        f"{result.insufficient_data_count}"
    )
    print()
    print("Frequência das classificações:")

    for code, count in summary["classification_counts"].items():
        if count:
            label = CLASSIFICATION_LABELS.get(code, code)
            print(f"  {label}: {count}")

    print()
    print("RETORNOS FUTUROS")
    print("-" * 58)

    for horizon, metrics in summary["overall_by_horizon"].items():
        print(
            f"{horizon}: "
            f"{metrics['samples']} amostras | "
            f"média {_format_percent(metrics['mean_return_percent'])} | "
            f"mediana {_format_percent(metrics['median_return_percent'])}"
        )
        print(
            "  Acerto direcional (somente alta/baixa): "
            f"{_format_percent(metrics['directional_accuracy_percent'])} "
            f"({metrics['directional_hits']}/"
            f"{metrics['directional_samples']})"
        )

    print()
    print("Acurácia direcional exclui recuperação inicial, correção e lateralização.")
    print("As observações horárias se sobrepõem; não são amostras independentes.")
    print("Esta é uma avaliação preditiva, não uma simulação de operações.")
    print("Não inclui taxas, spread, slippage ou regras de execução.")
    print()
    print(f"CSV:  {csv_path}")
    print(f"JSON: {json_path}")


async def _execute_backtest(
    symbol: str,
    start_time_ms: int,
    end_time_ms: int,
) -> BacktestResult:
    settings = load_settings(require_telegram_token=False)

    async with httpx.AsyncClient(
        timeout=httpx.Timeout(10.0, connect=5.0),
        limits=httpx.Limits(
            max_connections=5,
            max_keepalive_connections=2,
            keepalive_expiry=30.0,
        ),
        headers={"User-Agent": "PyCriptoCoinBot-Backtest/1.0"},
    ) as client:
        return await run_backtest(
            symbol=symbol,
            start_time_ms=start_time_ms,
            end_time_ms=end_time_ms,
            settings=settings,
            client=client,
        )


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    symbol = args.symbol.strip().upper()

    if not symbol or not symbol.isalnum():
        parser.error("--symbol deve conter somente letras e números.")

    try:
        start_time_ms, end_time_ms = _date_range_to_milliseconds(
            args.start,
            args.end,
        )
        result = asyncio.run(
            _execute_backtest(
                symbol=symbol,
                start_time_ms=start_time_ms,
                end_time_ms=end_time_ms,
            )
        )

        if not result.observations:
            raise RuntimeError(
                "Nenhuma classificação válida foi produzida. "
                "Verifique o par, o período e o histórico disponível."
            )

        output_dir = args.output_dir.expanduser()
        if not output_dir.is_absolute():
            output_dir = PROJECT_ROOT / output_dir

        csv_path, json_path = export_backtest_files(
            result,
            output_dir,
        )
        summary = summarize_backtest(result)
        print_backtest_summary(
            result,
            summary,
            csv_path,
            json_path,
        )

    except KeyboardInterrupt:
        raise SystemExit(130) from None
    except Exception as error:
        parser.exit(
            status=1,
            message=f"Erro ao executar o backtesting: {error}\n",
        )


if __name__ == "__main__":
    main()
