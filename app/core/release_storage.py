import hashlib
import logging
import os
import re
import secrets
import stat
from pathlib import Path

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

logger = logging.getLogger(__name__)

KEY = re.compile(r"[0-9a-f]{48}\Z")
EXTENSIONS = {".zip": ("application/zip", b"PK\x03\x04"), ".tar.gz": ("application/gzip", b"\x1f\x8b"), ".tgz": ("application/gzip", b"\x1f\x8b"), ".pdf": ("application/pdf", b"%PDF-"), ".txt": ("text/plain", None)}


def storage_root(settings, create=True):
    root = settings.release_storage_dir
    static = Path(__file__).resolve().parents[1] / "static"
    try:
        if (settings.app_env == "production" and not root.is_absolute()) or root.resolve().is_relative_to(static.resolve()) or any(part.is_symlink() for part in (root, *root.parents)):
            raise HTTPException(503, "release_storage_failed")
        if create:
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not root.is_dir() or root.is_symlink() or root.stat().st_mode & 0o022:
            raise OSError("Unsafe release storage")
    except (OSError, RuntimeError) as exc:
        raise HTTPException(503, "release_storage_failed") from exc
    return root


def open_shard(settings, key, create=True):
    if KEY.fullmatch(str(key or "")) is None:
        raise HTTPException(404, "not_found")
    root = storage_root(settings, create)
    root_fd = None
    shard_fd = None
    try:
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        if os.fstat(root_fd).st_mode & 0o022:
            raise OSError("Unsafe release storage")
        if create:
            try:
                os.mkdir(key[:2], mode=0o700, dir_fd=root_fd)
            except FileExistsError:
                pass
        shard_fd = os.open(key[:2], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root_fd)
        if os.fstat(shard_fd).st_mode & 0o022:
            raise OSError("Unsafe release shard")
        return shard_fd
    except OSError as exc:
        if shard_fd is not None:
            os.close(shard_fd)
        raise HTTPException(503, "release_storage_failed") from exc
    finally:
        if root_fd is not None:
            os.close(root_fd)


def validate_upload_name(name, mime, settings):
    name = str(name or "").strip()
    if not name or len(name) > 255 or name in {".", ".."} or "/" in name or "\\" in name or name.startswith(".") or any(ord(char) < 32 or ord(char) == 127 for char in name):
        raise HTTPException(422, "release_invalid_file")
    extension = next((suffix for suffix in sorted(EXTENSIONS, key=len, reverse=True) if name.lower().endswith(suffix)), None)
    if extension not in settings.release_allowed_extensions or extension not in EXTENSIONS or mime not in settings.release_allowed_media_types or mime != EXTENSIONS[extension][0]:
        raise HTTPException(422, "release_invalid_file")
    return name, extension


async def store_upload(settings, upload):
    return await run_in_threadpool(store_upload_sync, settings, upload)


def store_upload_sync(settings, upload):
    name, extension = validate_upload_name(upload.filename, upload.content_type, settings)
    key = secrets.token_hex(24)
    temporary = f".{key}.part"
    digest = hashlib.sha256()
    size = 0
    first = b""
    descriptor = None
    shard_fd = open_shard(settings, key)
    linked = False
    try:
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=shard_fd)
        with os.fdopen(descriptor, "wb") as stream:
            descriptor = None
            while chunk := upload.file.read(65536):
                size += len(chunk)
                if size > settings.release_asset_max_bytes:
                    raise HTTPException(413, "release_file_too_large")
                if len(first) < 8:
                    first += chunk[:8 - len(first)]
                digest.update(chunk)
                stream.write(chunk)
            if size == 0:
                raise HTTPException(422, "release_invalid_file")
            magic = EXTENSIONS[extension][1]
            if (magic and not first.startswith(magic)) or (extension == ".txt" and b"\x00" in first):
                raise HTTPException(422, "release_invalid_file")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, key, src_dir_fd=shard_fd, dst_dir_fd=shard_fd, follow_symlinks=False)
        linked = True
        os.unlink(temporary, dir_fd=shard_fd)
    except OSError as exc:
        if linked:
            try:
                os.unlink(key, dir_fd=shard_fd)
            except OSError:
                logger.warning("Release finalized upload cleanup failed")
        raise HTTPException(503, "release_storage_failed") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
        if shard_fd is not None:
            try:
                os.unlink(temporary, dir_fd=shard_fd)
            except FileNotFoundError:
                pass
            except OSError:
                logger.warning("Release temporary upload cleanup failed")
            finally:
                os.close(shard_fd)
    return key, name, size, digest.hexdigest()


def open_file(settings, key):
    descriptor = None
    try:
        shard_fd = open_shard(settings, key, create=False)
        try:
            descriptor = os.open(key, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=shard_fd)
        finally:
            os.close(shard_fd)
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            os.close(descriptor)
            descriptor = None
            raise HTTPException(404, "not_found")
        return os.fdopen(descriptor, "rb")
    except OSError as exc:
        if descriptor is not None:
            os.close(descriptor)
        raise HTTPException(404, "not_found") from exc


def delete_file(settings, key):
    shard_fd = open_shard(settings, key)
    try:
        try:
            os.unlink(key, dir_fd=shard_fd)
        except FileNotFoundError:
            pass
    finally:
        os.close(shard_fd)
