import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from pycriptocoin_bot.infrastructure.binance.http import request_json
from pycriptocoin_bot.infrastructure.binance.prices import BinanceAPIError, get_asset_name


logger = logging.getLogger(__name__)

CATALOG_REFRESH_SECONDS = 60 * 60

QUOTE_ASSET_PRIORITY = (
    "USDT",
    "USDC",
    "FDUSD",
    "BTC",
    "BNB",
    "ETH",
    "EUR",
    "BRL",
    "TRY",
    "TUSD",
)

ASSET_ALIASES = {
    "BITCOIN": "BTC",
    "BTC": "BTC",
    "ETHEREUM": "ETH",
    "ETH": "ETH",
    "SOLANA": "SOL",
    "SOL": "SOL",
    "BINANCECOIN": "BNB",
    "BNB": "BNB",
    "CARDANO": "ADA",
    "ADA": "ADA",
    "RIPPLE": "XRP",
    "XRP": "XRP",
    "DOGECOIN": "DOGE",
    "DOGE": "DOGE",
}


@dataclass(frozen=True)
class SpotSymbol:
    """Representa um par Spot ativo disponibilizado pela Binance."""

    symbol: str
    base_asset: str
    quote_asset: str

    @property
    def asset_name(self) -> str:
        """Retorna o nome conhecido ou o ticker do ativo-base."""

        return get_asset_name(self.base_asset)


def normalize_symbol_query(value: str) -> str:
    """Normaliza tickers e pares, aceitando também a notação ETH/BTC."""

    return "".join(
        character
        for character in value.strip().upper()
        if character.isalnum()
    )


def _quote_sort_key(item: SpotSymbol) -> tuple[int, str, str]:
    try:
        priority = QUOTE_ASSET_PRIORITY.index(item.quote_asset)
    except ValueError:
        priority = len(QUOTE_ASSET_PRIORITY)

    return priority, item.quote_asset, item.symbol


class BinanceSymbolCatalog:
    """
    Consulta e mantém em memória o catálogo de pares Spot da Binance.

    Apenas símbolos com status TRADING e isSpotTradingAllowed=True são
    disponibilizados para cadastro, preço e alertas.
    """

    def __init__(
        self,
        base_url: str,
        client: httpx.AsyncClient | None = None,
        refresh_seconds: int = CATALOG_REFRESH_SECONDS,
    ) -> None:
        if refresh_seconds < 1:
            raise ValueError("O intervalo de atualização deve ser positivo.")

        self.base_url = base_url.rstrip("/")
        self.client = client
        self.refresh_seconds = refresh_seconds
        self._symbols: dict[str, SpotSymbol] = {}
        self._expires_at = 0.0
        self._refresh_lock = asyncio.Lock()

    async def get_symbols(
        self,
        force_refresh: bool = False,
    ) -> tuple[SpotSymbol, ...]:
        """Retorna o catálogo em cache ou atualiza pela API pública."""

        now = time.monotonic()

        if (
            not force_refresh
            and self._symbols
            and now < self._expires_at
        ):
            return tuple(self._symbols.values())

        async with self._refresh_lock:
            now = time.monotonic()

            if (
                not force_refresh
                and self._symbols
                and now < self._expires_at
            ):
                return tuple(self._symbols.values())

            url = f"{self.base_url}/api/v3/exchangeInfo"

            try:
                response: Any = await request_json(
                    url,
                    {},
                    self.client,
                )
            except (httpx.RequestError, httpx.HTTPStatusError) as error:
                raise BinanceAPIError(
                    "Não foi possível atualizar o catálogo Spot da Binance."
                ) from error

            if not isinstance(response, dict):
                raise BinanceAPIError(
                    "A Binance retornou um catálogo em formato inválido."
                )

            raw_symbols = response.get("symbols")

            if not isinstance(raw_symbols, list):
                raise BinanceAPIError(
                    "A resposta da Binance não contém a lista de símbolos."
                )

            parsed: dict[str, SpotSymbol] = {}

            for item in raw_symbols:
                if not isinstance(item, dict):
                    continue

                symbol = item.get("symbol")
                base_asset = item.get("baseAsset")
                quote_asset = item.get("quoteAsset")

                if (
                    item.get("status") != "TRADING"
                    or item.get("isSpotTradingAllowed") is not True
                    or not isinstance(symbol, str)
                    or not isinstance(base_asset, str)
                    or not isinstance(quote_asset, str)
                ):
                    continue

                normalized_symbol = normalize_symbol_query(symbol)
                normalized_base = normalize_symbol_query(base_asset)
                normalized_quote = normalize_symbol_query(quote_asset)

                if not all(
                    (normalized_symbol, normalized_base, normalized_quote)
                ):
                    continue

                parsed[normalized_symbol] = SpotSymbol(
                    symbol=normalized_symbol,
                    base_asset=normalized_base,
                    quote_asset=normalized_quote,
                )

            if not parsed:
                raise BinanceAPIError(
                    "A Binance não retornou pares Spot ativos."
                )

            self._symbols = parsed
            self._expires_at = time.monotonic() + self.refresh_seconds

            logger.info(
                "Catálogo Spot da Binance atualizado: %s pares ativos.",
                len(parsed),
            )

            return tuple(parsed.values())

    async def get_symbol(self, symbol: str) -> SpotSymbol | None:
        """Busca um par pelo símbolo completo, como ETHBTC."""

        normalized = normalize_symbol_query(symbol)

        if not normalized:
            return None

        symbols = await self.get_symbols()
        return next(
            (item for item in symbols if item.symbol == normalized),
            None,
        )

    async def resolve(self, query: str) -> SpotSymbol | None:
        """
        Resolve um par completo ou um ativo-base.

        Ao receber somente o ticker/nome do ativo, prefere USDT, depois
        USDC e os demais ativos de cotação definidos na prioridade.
        """

        normalized = normalize_symbol_query(query)

        if not normalized:
            return None

        symbols = await self.get_symbols()

        exact_pair = next(
            (item for item in symbols if item.symbol == normalized),
            None,
        )

        if exact_pair is not None:
            return exact_pair

        base_asset = ASSET_ALIASES.get(normalized, normalized)
        candidates = [
            item
            for item in symbols
            if item.base_asset == base_asset
        ]

        if not candidates:
            return None

        return min(candidates, key=_quote_sort_key)

    async def search(
        self,
        query: str,
        limit: int = 10,
    ) -> tuple[SpotSymbol, ...]:
        """Pesquisa pares por ticker, nome conhecido ou símbolo completo."""

        if not 1 <= limit <= 20:
            raise ValueError("O limite da pesquisa deve estar entre 1 e 20.")

        normalized = normalize_symbol_query(query)

        if not normalized:
            return ()

        symbols = await self.get_symbols()

        exact_pair = next(
            (item for item in symbols if item.symbol == normalized),
            None,
        )

        if exact_pair is not None:
            return (exact_pair,)

        base_asset = ASSET_ALIASES.get(normalized, normalized)
        matches = [
            item
            for item in symbols
            if (
                item.base_asset == base_asset
                or item.base_asset.startswith(base_asset)
                or item.symbol.startswith(normalized)
            )
        ]

        matches.sort(
            key=lambda item: (
                0 if item.base_asset == base_asset else 1,
                *_quote_sort_key(item),
            )
        )

        return tuple(matches[:limit])
