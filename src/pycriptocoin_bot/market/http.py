import asyncio
import logging
from collections.abc import Mapping
from typing import Any

import httpx


logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_BASE_DELAY_SECONDS = 1.0
RETRYABLE_STATUS_CODES = {408, 429, 500, 502, 503, 504}


async def request_json(
    url: str,
    params: Mapping[str, str | int],
    client: httpx.AsyncClient | None = None,
) -> Any:
    """Executa GET JSON com retry limitado para falhas transitórias."""

    if client is not None:
        return await _request_with_client(client, url, params)

    async with httpx.AsyncClient(timeout=10.0) as temporary_client:
        return await _request_with_client(temporary_client, url, params)


async def _request_with_client(
    client: httpx.AsyncClient,
    url: str,
    params: Mapping[str, str | int],
) -> Any:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = await client.get(url, params=params)

            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < MAX_ATTEMPTS
            ):
                retry_after = response.headers.get("Retry-After")
                try:
                    delay = float(retry_after) if retry_after else (
                        RETRY_BASE_DELAY_SECONDS * (2 ** (attempt - 1))
                    )
                except ValueError:
                    delay = RETRY_BASE_DELAY_SECONDS * (2 ** (attempt - 1))

                delay = min(max(delay, 0.0), 30.0)
                logger.warning(
                    "Resposta HTTP %s da Binance; nova tentativa %s/%s em %.1fs.",
                    response.status_code,
                    attempt + 1,
                    MAX_ATTEMPTS,
                    delay,
                )
                await asyncio.sleep(delay)
                continue

            response.raise_for_status()

            try:
                return response.json()
            except ValueError as error:
                raise httpx.DecodingError(
                    "A Binance retornou JSON inválido.",
                    request=response.request,
                ) from error

        except httpx.HTTPStatusError:
            raise
        except (httpx.TimeoutException, httpx.NetworkError, httpx.DecodingError):
            if attempt >= MAX_ATTEMPTS:
                raise

            delay = RETRY_BASE_DELAY_SECONDS * (2 ** (attempt - 1))
            logger.warning(
                "Falha transitória na comunicação com a Binance; "
                "nova tentativa %s/%s em %.1fs.",
                attempt + 1,
                MAX_ATTEMPTS,
                delay,
            )
            await asyncio.sleep(delay)

    raise RuntimeError("A consulta à Binance terminou sem resposta.")
