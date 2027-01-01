"""Plain-text documents with lossless decoding and conflict-aware local saves."""
import codecs
from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import stat
import tempfile


class ConflictError(OSError):
    """An existing file needs explicit overwrite confirmation."""


_BOMS = {"utf-8-sig": codecs.BOM_UTF8, "utf-16-le": codecs.BOM_UTF16_LE,
         "utf-16-be": codecs.BOM_UTF16_BE}


def _decode(data):
    for encoding, marker in _BOMS.items():
        if data.startswith(marker):
            return data[len(marker):].decode("utf-8" if encoding == "utf-8-sig" else encoding), encoding
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return data.decode("cp1252"), "cp1252"


def _plain(text):
    if re.search(r"[\x00-\x08\x0e-\x1f\x7f-\x9f]", text):
        raise ValueError("This file contains binary data. Choose a plain text file.")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _target(path):
    # Save through a link to its actual file. Never replace the link itself.
    return path.resolve(strict=path.is_symlink())


def _info(target):
    try:
        info = target.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise OSError(f"Please choose a regular file. {target}")
    return info


def _revision(info):
    if info is not None:
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns,
                info.st_ctime_ns, info.st_mode, info.st_nlink)


def _permissions(target, temp, info):
    if hasattr(os, "chown"):
        created = temp.stat()
        if (created.st_uid, created.st_gid) != (info.st_uid, info.st_gid):
            os.chown(temp, info.st_uid, info.st_gid)
    os.chmod(temp, stat.S_IMODE(info.st_mode) & 0o777)
    if hasattr(os, "listxattr"):
        for attr in os.listxattr(target):
            if attr == "system.posix_acl_access" or attr.startswith("user."):
                os.setxattr(temp, attr, os.getxattr(target, attr))


def _commit(path, target, data, previous):
    if previous is not None:
        if previous.st_nlink > 1:
            raise OSError("This file has multiple hard links. Use Save As with a new name.")
        if not previous.st_mode & 0o222 or not os.access(target, os.W_OK):
            raise PermissionError(f"This file is read-only. {path}")
    # Complete the write on the destination filesystem before publishing it.
    tmp = tempfile.NamedTemporaryFile(dir=target.parent, prefix=".memphis-", delete=False)
    temp = Path(tmp.name)
    try:
        with tmp:
            tmp.write(data)
            tmp.flush()
            if previous is not None:
                _permissions(target, temp, previous)
            os.fsync(tmp.fileno())
        if _target(path) != target or _revision(_info(target)) != _revision(previous):
            raise ConflictError(f"{path.name} changed while saving. Overwrite it?")
        if previous is None:
            # A racing create must never get silently overwritten.
            try:
                os.link(temp, target)
            except FileExistsError as exc:
                raise ConflictError(f"{path.name} already exists. Replace it?") from exc
        else:
            os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


@dataclass
class Document:
    path: Path | None = None
    text: str = ""
    encoding: str = "utf-8"
    newline: str = "\n"
    _target: Path | None = field(default=None, repr=False)
    _revision: tuple | None = field(default=None, repr=False)

    @classmethod
    def load(cls, path):
        path = Path(path).absolute()
        target = _target(path)
        before = _info(target)
        if before is None:
            raise FileNotFoundError(f"File not found. {path}")
        data = target.read_bytes()
        revision = _revision(before)
        if _target(path) != target or _revision(_info(target)) != revision:
            raise OSError(f"{path.name} changed while opening. Try opening it again.")
        raw, encoding = _decode(data)
        first = re.search(r"\r\n?|\n", raw)
        return cls(path, _plain(raw), encoding, first.group() if first else "\n", target, revision)

    def save(self, path, text, overwrite=False):
        path = Path(path).absolute()
        target = _target(path)
        info = _info(target)
        if not overwrite:
            if path == self.path and self._revision is not None:
                if target != self._target or _revision(info) != self._revision:
                    raise ConflictError(f"{path.name} changed on disk. Save your version?")
            elif info is not None:
                raise ConflictError(f"{path.name} already exists. Replace it?")
        text = _plain(text)
        body = text.replace("\n", self.newline)
        codec = "utf-8" if self.encoding == "utf-8-sig" else self.encoding
        data = _BOMS.get(self.encoding, b"") + body.encode(codec)
        _commit(path, target, data, info)
        self.path, self.text = path, text
        self._target, self._revision = target, _revision(target.stat())
