"""SQLite path validation for the two cloud storage modes."""
import os
from pathlib import Path


def ephemeral_enabled(value):
    normalized = 'false' if value is None else value.strip().lower()
    if normalized in {'1', 'true'}:
        return True
    if normalized in {'0', 'false'}:
        return False
    raise RuntimeError('ALLOW_EPHEMERAL_DB must be 1, true, 0 or false')


def validate_database_url(url, ephemeral, *, temporary_root=Path('/tmp'), persistent_root=Path('/data')):
    root = (temporary_root if ephemeral else persistent_root).resolve()
    error = (f'DATABASE_URL must point to a writable SQLite file under {root}. '
             'For Render Free, set ALLOW_EPHEMERAL_DB=1 and DATABASE_URL=sqlite:////tmp/shopora.db.')
    prefix = 'sqlite:///'
    if not url.startswith(prefix) or any(marker in url for marker in ('?', '#', '\x00')):
        raise RuntimeError(error)
    try:
        path = Path(url.removeprefix(prefix))
        if not path.is_absolute():
            raise RuntimeError(error)
        path = path.resolve()
        if path == root or not path.is_relative_to(root) or not root.is_dir():
            raise RuntimeError(error)
        if ephemeral:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if (not path.parent.is_dir() or not os.access(path.parent, os.W_OK | os.X_OK)
                or (path.exists() and (not path.is_file() or not os.access(path, os.W_OK)))):
            raise RuntimeError(error)
    except OSError:
        raise RuntimeError(error) from None
    return prefix + path.as_posix()
