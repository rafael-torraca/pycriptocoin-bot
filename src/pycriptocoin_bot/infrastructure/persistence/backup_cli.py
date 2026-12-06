import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path

from pycriptocoin_bot.core.config import Settings, load_settings
from pycriptocoin_bot.core.logging_config import configure_logging
from pycriptocoin_bot.infrastructure.persistence.backup import backup_database


logger = logging.getLogger(__name__)


def remove_expired_backups(
    backup_dir: Path,
    retention_days: int,
    now: datetime | None = None,
) -> int:
    """Remove backups antigos, preservando apenas arquivos do padrão do bot."""

    if retention_days < 1:
        raise ValueError("O prazo de retenção precisa ser de pelo menos 1 dia.")

    backup_dir = Path(backup_dir)

    if not backup_dir.is_dir():
        return 0

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)

    cutoff_timestamp = (
        current_time - timedelta(days=retention_days)
    ).timestamp()

    removed = 0

    for backup_path in backup_dir.glob("crypto_alert_*.db"):
        try:
            if (
                backup_path.is_file()
                and backup_path.stat().st_mtime < cutoff_timestamp
            ):
                backup_path.unlink()
                removed += 1
        except FileNotFoundError:
            # Outro processo pode ter removido o arquivo após o glob.
            continue

    return removed


def run_backup(
    settings: Settings,
    now: datetime | None = None,
) -> tuple[Path, int]:
    """Cria um backup com nome único e remove arquivos fora da retenção."""

    current_time = now or datetime.now(timezone.utc)
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)

    timestamp = current_time.astimezone(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    backup_path = settings.database_backup_dir / (
        f"crypto_alert_{timestamp}.db"
    )

    backup_database(
        settings.database_path,
        backup_path,
    )

    removed = remove_expired_backups(
        settings.database_backup_dir,
        settings.database_backup_retention_days,
        now=current_time,
    )

    return backup_path, removed


def main() -> None:
    """Executa um backup para uso manual ou por agendadores do sistema."""

    settings = load_settings()
    configure_logging(settings)

    logger.info("Iniciando backup agendado do banco SQLite.")

    backup_path, removed = run_backup(settings)

    logger.info("Backup SQLite criado com sucesso: %s", backup_path)
    logger.info(
        "Backups antigos removidos pela política de retenção: %s.",
        removed,
    )


if __name__ == "__main__":
    main()
