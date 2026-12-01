import io
import os
import re
import secrets
import stat
import warnings
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select

from app.core.models import DeveloperProfile, MediaAsset, Project, ProjectImage

INPUT_MIME = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
KEY_PATTERN = re.compile(r"[0-9a-f]{48}\.webp\Z")


async def read_image_upload(upload: UploadFile, limit: int) -> bytes:
    chunks = bytearray()
    while part := await upload.read(min(65536, limit + 1 - len(chunks))):
        chunks.extend(part)
        if len(chunks) > limit:
            raise HTTPException(413, "media_too_large")
    if not chunks:
        raise HTTPException(422, "media_invalid")
    return bytes(chunks)


def encode_image(data: bytes, declared_mime: str | None, max_pixels: int, max_dimension: int, quality: int) -> tuple[bytes, str, int, int]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(data))
        with image:
            input_format = image.format
            if input_format not in INPUT_MIME or declared_mime != INPUT_MIME[input_format] or getattr(image, "n_frames", 1) != 1:
                raise HTTPException(422, "media_invalid")
            if image.width < 1 or image.height < 1 or image.width * image.height > max_pixels:
                raise HTTPException(422, "media_invalid")
            image.load()
            upright = ImageOps.exif_transpose(image)
            upright.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)
            has_alpha = "A" in upright.getbands() or "transparency" in upright.info
            mode = "RGBA" if has_alpha else "RGB"
            clean = Image.new(mode, upright.size)
            clean.paste(upright.convert(mode))
            output = io.BytesIO()
            clean.save(output, format="WEBP", quality=quality, method=4)
            return output.getvalue(), INPUT_MIME[input_format], clean.width, clean.height
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise HTTPException(422, "media_invalid") from exc


def media_root(settings, create=True) -> Path:
    root = settings.media_storage_dir
    try:
        if settings.app_env == "production" and not root.is_absolute():
            raise HTTPException(503, "media_storage_failed")
        static_root = Path(__file__).resolve().parents[1] / "static"
        if root.resolve().is_relative_to(static_root.resolve()):
            raise HTTPException(503, "media_storage_failed")
        if any(part.is_symlink() for part in (root, *root.parents)):
            raise HTTPException(503, "media_storage_failed")
        if create:
            root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not root.is_dir() or root.is_symlink() or root.stat().st_mode & 0o022:
            raise HTTPException(503, "media_storage_failed")
    except OSError as exc:
        raise HTTPException(503, "media_storage_failed") from exc
    return root


def media_path(settings, key: str, create=True) -> Path:
    if KEY_PATTERN.fullmatch(key) is None:
        raise HTTPException(404, "not_found")
    root = media_root(settings, create)
    shard = root / key[:2]
    try:
        if shard.is_symlink():
            raise HTTPException(503, "media_storage_failed")
        if create:
            shard.mkdir(mode=0o700, exist_ok=True)
        if not shard.is_dir() or shard.is_symlink() or shard.stat().st_mode & 0o022:
            raise HTTPException(503, "media_storage_failed")
    except OSError as exc:
        raise HTTPException(503, "media_storage_failed") from exc
    return shard / key


def write_media(settings, data: bytes) -> str:
    key = f"{secrets.token_hex(24)}.webp"
    path = media_path(settings, key)
    created = False
    try:
        shard_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            descriptor = os.open(path.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=shard_fd)
            created = True
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        finally:
            os.close(shard_fd)
    except OSError as exc:
        if created:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
        raise HTTPException(503, "media_storage_failed") from exc
    return key


def open_media(settings, key: str):
    path = media_path(settings, key, create=False)
    try:
        shard_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            descriptor = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=shard_fd)
        finally:
            os.close(shard_fd)
        try:
            regular = stat.S_ISREG(os.fstat(descriptor).st_mode)
        except OSError:
            os.close(descriptor)
            raise
        if not regular:
            os.close(descriptor)
            raise HTTPException(404, "not_found")
        return os.fdopen(descriptor, "rb")
    except OSError as exc:
        raise HTTPException(404, "not_found") from exc


def used_bytes(db, owner_id: int) -> int:
    return db.scalar(select(func.coalesce(func.sum(MediaAsset.file_size), 0)).where(MediaAsset.owner_id == owner_id)) or 0


def retire_media(db, asset: MediaAsset | None) -> None:
    if asset is not None:
        asset.state = "pending_delete"


def clean_retired_media(factory, settings, media_id: int) -> None:
    with factory.begin() as db:
        asset = db.get(MediaAsset, media_id)
        if asset is None or asset.state != "pending_delete":
            return
        linked = db.scalar(select(DeveloperProfile.user_id).where(DeveloperProfile.avatar_media_id == media_id))
        linked = linked or db.scalar(select(Project.id).where(Project.cover_media_id == media_id))
        linked = linked or db.scalar(select(ProjectImage.id).where(ProjectImage.media_id == media_id))
        if linked:
            return
        try:
            path = media_path(settings, asset.storage_key)
            path.unlink(missing_ok=True)
        except (OSError, HTTPException):
            return
        db.delete(asset)
