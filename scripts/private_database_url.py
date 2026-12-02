import os
import stat
from pathlib import Path

from sqlalchemy.engine import make_url


def read_url(path: Path):
    if not path.is_absolute():
        raise ValueError("Invalid private URL file")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    descriptor = os.open(path, flags)
    try:
        details = os.fstat(descriptor)
        if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1 or details.st_uid != os.geteuid() or stat.S_IMODE(details.st_mode) & 0o077 or details.st_size > 8192:
            raise ValueError("Invalid private URL file")
        parts = []
        remaining = 8193
        while remaining:
            chunk = os.read(descriptor, remaining)
            if not chunk:
                break
            parts.append(chunk)
            remaining -= len(chunk)
        content = b"".join(parts)
        completed = os.fstat(descriptor)
        if len(content) != details.st_size or (details.st_dev, details.st_ino, details.st_size, details.st_mtime_ns, details.st_ctime_ns) != (completed.st_dev, completed.st_ino, completed.st_size, completed.st_mtime_ns, completed.st_ctime_ns):
            raise ValueError("Invalid private URL file")
        value = content.decode("utf-8").strip()
        if any(char in value for char in "\r\n\x00"):
            raise ValueError("Invalid MariaDB URL")
        url = make_url(value)
        if url.drivername != "mysql+pymysql" or not url.database or not url.host or not url.username or url.query:
            raise ValueError("Invalid MariaDB URL")
        return url
    finally:
        os.close(descriptor)
