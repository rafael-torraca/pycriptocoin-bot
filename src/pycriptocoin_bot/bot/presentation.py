"""Pequenos formatadores reutilizados nas mensagens do Telegram."""


CLASSIFICATION_EMOJIS = {
    "strong_bullish": "🟢",
    "bullish": "🟢",
    "early_recovery": "🔵",
    "sideways": "⚪",
    "correction": "🟠",
    "bearish": "🔴",
    "strong_bearish": "🔴",
    "insufficient_data": "⚪",
}


def classification_emoji(code: str) -> str:
    """Retorna o emoji correspondente à classificação do mercado."""

    return CLASSIFICATION_EMOJIS.get(code, "⚪")


def split_telegram_message(
    message: str,
    max_length: int = 4000,
) -> list[str]:
    """
    Divide uma mensagem em partes que respeitam o limite do Telegram.

    Preserva as quebras de linha e evita dividir palavras sempre que
    possível. Linhas ou palavras excepcionalmente longas são divididas.
    """

    if max_length < 1:
        raise ValueError("O tamanho máximo da mensagem deve ser positivo.")

    chunks: list[str] = []
    current_chunk = ""

    for line in message.splitlines():
        pieces = [line]

        if len(line) > max_length:
            pieces = []
            current_piece = ""

            for word in line.split():
                if len(word) > max_length:
                    if current_piece:
                        pieces.append(current_piece)
                        current_piece = ""

                    pieces.extend(
                        word[position:position + max_length]
                        for position in range(0, len(word), max_length)
                    )
                    continue

                candidate = (
                    f"{current_piece} {word}"
                    if current_piece
                    else word
                )

                if len(candidate) > max_length:
                    if current_piece:
                        pieces.append(current_piece)
                    current_piece = word
                else:
                    current_piece = candidate

            if current_piece:
                pieces.append(current_piece)

        for piece in pieces:
            candidate = (
                f"{current_chunk}\n{piece}"
                if current_chunk
                else piece
            )

            if len(candidate) > max_length:
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = piece
            else:
                current_chunk = candidate

    if current_chunk:
        chunks.append(current_chunk)

    return chunks
