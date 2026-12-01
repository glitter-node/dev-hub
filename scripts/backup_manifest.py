import argparse
import hashlib
import json
import os
import stat
from pathlib import Path


def checked_root(value):
    root = Path(value).absolute()
    if not root.is_dir() or any(part.is_symlink() for part in (root, *root.parents)):
        raise ValueError("Backup root must be a real directory")
    return root.resolve()


def checked_manifest(value, root):
    path = Path(value).absolute()
    if any(part.is_symlink() for part in (path, *path.parents)) or path.resolve().is_relative_to(root):
        raise ValueError("Manifest must be outside the backup tree without symlinks")
    return path


def digest_file(path):
    digest = hashlib.sha256()
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Only regular backup files are supported")
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
        after = os.fstat(source.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise ValueError("Backup changed during verification")
    return {"size": after.st_size, "sha256": digest.hexdigest()}


def scan(root):
    records = {}
    def fail(error):
        raise error
    for directory, directories, names in os.walk(root, followlinks=False, onerror=fail):
        parent = Path(directory)
        for name in directories:
            if (parent / name).is_symlink():
                raise ValueError("Symlink in backup tree")
        for name in sorted(names):
            path = parent / name
            if not stat.S_ISREG(path.lstat().st_mode):
                raise ValueError("Non-regular file in backup tree")
            records[path.relative_to(root).as_posix()] = digest_file(path)
    if not records:
        raise ValueError("Backup tree contains no files")
    return records


def main():
    parser = argparse.ArgumentParser(description="Create or verify an offline backup SHA-256 manifest")
    parser.add_argument("operation", choices=("create", "verify"))
    parser.add_argument("backup_directory")
    parser.add_argument("manifest")
    args = parser.parse_args()
    try:
        root = checked_root(args.backup_directory)
        manifest = checked_manifest(args.manifest, root)
        if args.operation == "create":
            files = scan(root)
            descriptor = os.open(manifest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as output:
                json.dump({"format": 1, "files": files}, output, sort_keys=True)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            print(f"backup_manifest_created=True, files={len(files)}")
            return
        if not stat.S_ISREG(manifest.lstat().st_mode):
            raise ValueError("Manifest must be a regular file")
        with os.fdopen(os.open(manifest, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "r", encoding="utf-8") as source:
            expected = json.load(source)
        if not isinstance(expected, dict) or expected.get("format") != 1 or not isinstance(expected.get("files"), dict):
            raise ValueError("Invalid backup manifest")
        actual = scan(root)
        matched = actual == expected["files"]
        print(f"backup_manifest_matches={matched}, files={len(actual)}")
        raise SystemExit(0 if matched else 1)
    except (OSError, ValueError, TypeError) as exc:
        print(f"backup_manifest_failed={type(exc).__name__}")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
