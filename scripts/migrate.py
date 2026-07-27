"""Apply pending yoyo migrations. Run before starting the app in production."""

import sys
from pathlib import Path

# Allow running as `python scripts/migrate.py` from the project root.
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from yoyo import get_backend, read_migrations

from app.config import settings


def main() -> None:
    backend = get_backend(settings.database_url)
    migrations = read_migrations(str(Path(__file__).parent.parent / "migrations"))
    with backend.lock():
        pending = backend.to_apply(migrations)
        if not pending:
            print("No pending migrations.")
            return
        backend.apply_migrations(pending)
        print(f"Applied {len(list(pending))} migration(s).")


if __name__ == "__main__":
    main()
