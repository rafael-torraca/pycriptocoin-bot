import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


def backup_database(
    database_path: Path,
    backup_path: Path,
) -> None:
    """Cria um backup consistente do SQLite usando a API nativa de backup."""

    database_path = Path(database_path)
    backup_path = Path(backup_path)

    if not database_path.is_file():
        raise FileNotFoundError(
            f"Banco de dados não encontrado: {database_path}"
        )

    backup_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if database_path.resolve() == backup_path.resolve():
        raise ValueError(
            "O arquivo de backup não pode ser o próprio banco de dados."
        )

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{backup_path.name}.",
        suffix=".tmp",
        dir=backup_path.parent,
    )
    os.close(file_descriptor)
    temporary_path = Path(temporary_name)

    try:
        # O context manager padrão de sqlite3 controla transações, mas não
        # fecha a conexão ao sair do bloco. closing() garante o fechamento,
        # necessário no Windows antes de renomear ou excluir o arquivo.
        with closing(sqlite3.connect(database_path)) as source:
            with closing(sqlite3.connect(temporary_path)) as destination:
                source.backup(destination)

                result = destination.execute(
                    "PRAGMA integrity_check"
                ).fetchone()

                if result is None or result[0] != "ok":
                    raise sqlite3.DatabaseError(
                        "O backup gerado não passou na verificação de integridade."
                    )

        # As conexões já estão fechadas neste ponto.
        temporary_path.replace(backup_path)

    except Exception:
        # O arquivo temporário também já está desbloqueado no Windows.
        temporary_path.unlink(missing_ok=True)
        raise
