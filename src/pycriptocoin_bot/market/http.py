import asyncio
import logging
import math
import time
from collections.abc import Mapping
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit

import httpx


logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_BASE_DELAY_SECONDS = 1.0
RETRYABLE_STATUS_CODES = {408, 500, 502, 503, 504}
RATE_LIMIT_STATUS_CODES = {418, 429}
RATE_LIMIT_FALLBACK_SECONDS = {
    418: 120.0,
    429: 60.0,
}

# O limite da Binance é aplicado ao IP. O cooldown por host impede que os
# próximos ciclos do monitor continuem consultando a API durante a restrição.
_HOST_COOLDOWNS: dict[str, float] = {}


class BinanceCooldownError(httpx.RequestError):
    """Indica que uma consulta foi ignorada durante um cooldown da Binance."""

    def __init__(
        self,
        message: str,
        request: httpx.Request,
        retry_after_seconds: float,
    ) -> None:
        super().__init__(message, request=request)
        self.retry_after_seconds = retry_after_seconds


def _parse_retry_after(
    value: str | None,
    now: datetime | None = None,
) -> float | None:
    """Interpreta Retry-After como segundos ou data HTTP."""

    if not value:
        return None

    try:
        seconds = float(value)
        if math.isfinite(seconds):
            return max(0.0, seconds)
    except ValueError:
        pass

    try:
        retry_at = parsedate_to_datetime(value)
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)

        current_time = now or datetime.now(timezone.utc)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=timezone.utc)

        return max(
            0.0,
            (retry_at - current_time).total_seconds(),
        )
    except (TypeError, ValueError, OverflowError):
        return None


def _host_key(url: str) -> str:
    parsed_url = urlsplit(url)
    return (parsed_url.netloc or parsed_url.path).lower()


def _check_host_cooldown(url: str) -> None:
    """Impede uma nova chamada enquanto a Binance mantém a restrição."""

    host = _host_key(url)
    deadline = _HOST_COOLDOWNS.get(host)

    if deadline is None:
        return

    remaining = deadline - time.monotonic()

    if remaining <= 0:
        _HOST_COOLDOWNS.pop(host, None)
        return

    request = httpx.Request("GET", url)
    raise BinanceCooldownError(
        (
            f"Consulta à Binance ignorada: cooldown ativo para {host}; "
            f"tente novamente em aproximadamente {remaining:.0f}s."
        ),
        request=request,
        retry_after_seconds=remaining,
    )


def _activate_host_cooldown(
    url: str,
    retry_after_seconds: float,
) -> None:
    host = _host_key(url)
    new_deadline = time.monotonic() + retry_after_seconds
    current_deadline = _HOST_COOLDOWNS.get(host, 0.0)

    # Uma nova resposta não pode reduzir um cooldown já em andamento.
    _HOST_COOLDOWNS[host] = max(current_deadline, new_deadline)


async def request_json(
    url: str,
    params: Mapping[str, str | int],
    client: httpx.AsyncClient | None = None,
) -> Any:
    """Executa GET JSON com retry limitado e respeito aos limites da Binance."""

    _check_host_cooldown(url)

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

            if response.status_code in RATE_LIMIT_STATUS_CODES:
                retry_after = _parse_retry_after(
                    response.headers.get("Retry-After")
                )
                if retry_after is None:
                    retry_after = RATE_LIMIT_FALLBACK_SECONDS[
                        response.status_code
                    ]

                _activate_host_cooldown(url, retry_after)
                logger.warning(
                    "Binance respondeu HTTP %s. Novas consultas para %s "
                    "serão suspensas por %.1fs.",
                    response.status_code,
                    _host_key(url),
                    retry_after,
                )
                response.raise_for_status()

            if (
                response.status_code in RETRYABLE_STATUS_CODES
                and attempt < MAX_ATTEMPTS
            ):
                retry_after = _parse_retry_after(
                    response.headers.get("Retry-After")
                )
                delay = (
                    RETRY_BASE_DELAY_SECONDS * (2 ** (attempt - 1))
                    if retry_after is None
                    else min(retry_after, 30.0)
                )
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
