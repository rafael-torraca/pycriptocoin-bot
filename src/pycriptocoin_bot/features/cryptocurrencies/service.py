"""Regras de negócio para identificação de criptomoedas acompanhadas."""

from collections.abc import Sequence

from pycriptocoin_bot.infrastructure.binance.catalog import (
    ASSET_ALIASES,
    QUOTE_ASSET_PRIORITY,
    normalize_symbol_query,
)


def find_tracked_symbol_for_removal(
    query: str,
    tracked_assets: Sequence,
) -> tuple[str, str] | None:
    """Localiza um ativo acompanhado mesmo após sair do catálogo Spot.

    Só retorna um resultado quando a consulta identifica exatamente
    um ativo da lista do usuário.
    """

    normalized_query = normalize_symbol_query(query)
    if not normalized_query:
        return None

    base_asset = ASSET_ALIASES.get(normalized_query, normalized_query)
    matches = [
        asset
        for asset in tracked_assets
        if (
            normalize_symbol_query(asset.symbol) == normalized_query
            or normalize_symbol_query(asset.asset_name) == normalized_query
            or any(
                normalize_symbol_query(asset.symbol)
                == f"{base_asset}{quote_asset}"
                for quote_asset in QUOTE_ASSET_PRIORITY
            )
        )
    ]

    if len(matches) != 1:
        return None

    return matches[0].symbol, matches[0].asset_name
