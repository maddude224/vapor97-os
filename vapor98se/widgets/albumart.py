"""Read-only Music artwork resolver. Call from a worker, never the GTK loop."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
import unicodedata
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from PIL import Image, ImageOps


CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache").absolute() / "vapor98se-widgets/covers"
MAX_BYTES = 16 * 1024 * 1024
_online_lock = threading.Lock()
_next_lookup = 0.0


class _TagReader(io.BufferedReader):
    """Allow seeking across a large song but cap total tag reads."""
    remaining = 2 * MAX_BYTES

    def read(self, size=-1):
        if size < 0:
            size = os.fstat(self.fileno()).st_size - self.tell()
        if not 0 <= size <= self.remaining:
            raise ValueError("metadata exceeds budget")
        data = super().read(size)
        self.remaining -= len(data)
        return data


def _embedded(track):
    import mutagen
    from mutagen.flac import Picture

    with _TagReader(track.open("rb", buffering=0)) as src:
        audio = mutagen.File(src)
    tags = getattr(audio, "tags", None) or {}
    pictures = list(getattr(audio, "pictures", []))
    if hasattr(tags, "getall"):
        pictures += tags.getall("APIC")
    if tags.get("covr"):
        return bytes(tags["covr"][0])
    for encoded in tags.get("metadata_block_picture", [])[:4]:
        pictures.append(Picture(base64.b64decode(encoded)))
    for picture in sorted(pictures, key=lambda p: p.type != 3):
        if picture.type in (0, 3) and picture.data:
            return picture.data
    if tags.get("coverart"):
        return base64.b64decode(tags["coverart"][0])


def _normalize(name):
    return "".join(ch for ch in unicodedata.normalize("NFKD", name.casefold()) if ch.isalnum())


def _adjacent(track, album):
    # Some rips use 00-artist-album-front-group.jpg alongside back and disc scans.
    candidates = []
    for p in track.parent.iterdir():
        if p.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
            continue
        stem = p.stem.casefold()
        words = set(re.split(r"[\W_]+", stem))
        if words & {"back", "rear", "tray", "inside", "booklet", "disc"}:
            continue
        if "front" in words:
            rank = 0
        elif words & {"cover", "folder", "albumart", "artwork"} or stem.startswith("albumart_"):
            rank = 1
        elif _normalize(stem) in {_normalize(album), _normalize(track.stem)}:
            rank = 2
        else:
            continue
        candidates.append((rank, len(stem), p))
    return [p for _, _, p in sorted(candidates)[:5]]


def _cache_file(*parts):
    key = hashlib.sha256(os.fsencode("\0".join(map(str, parts)))).hexdigest()
    return CACHE / (key + ".jpg")


def _thumbnail(data, dest):
    if not data or len(data) > MAX_BYTES:
        return ""
    with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP", "GIF", "BMP")) as im:
        if max(im.size) > 8192 or im.width * im.height > 24_000_000:
            return ""
        im.thumbnail((640, 640), Image.Resampling.LANCZOS)
        thumb = ImageOps.exif_transpose(im).convert("RGB")
        with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as temp:
            tmp = Path(temp.name)
        try:
            thumb.save(tmp, format="JPEG", quality=90)
            os.replace(tmp, dest)
        finally:
            tmp.unlink(missing_ok=True)
    return str(dest)


def _local(path, embedded=False):
    try:
        if path.is_symlink() or not path.is_file():
            return ""
        stat = path.stat()
        cached = _cache_file("file", path, stat.st_mtime_ns, stat.st_size)
        if cached.is_file():
            return str(cached)
        if embedded:
            data = _embedded(path)
        elif 0 < stat.st_size <= MAX_BYTES:
            with path.open("rb") as src:
                data = src.read(MAX_BYTES + 1)
        else:
            return ""
        return _thumbnail(data, cached)
    except Exception:
        # Malformed tags, unsupported images and stale mount handles are recoverable.
        return ""


class _PublicRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urlsplit(newurl)
        domain = u.hostname or ""
        if u.scheme != "https" or not any(domain == d or domain.endswith("." + d)
                                          for d in ("musicbrainz.org", "coverartarchive.org", "archive.org")):
            raise ValueError("unexpected cover redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _get(url, limit):
    req = Request(url, headers={"User-Agent": "Vapor98SE-AlbumArt/1.0 (personal desktop player)"})
    with build_opener(_PublicRedirects).open(req, timeout=5) as response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise ValueError("oversized response")
        return data


def _lookup(artist, album):
    # Only these two metadata fields leave the machine. Never send filenames.
    def terms(s):
        return " ".join(re.findall(r"[^\W_]+", s))

    query = f'releasegroup:"{terms(album)}" AND artist:"{terms(artist)}"'
    url = "https://musicbrainz.org/ws/2/release-group/?" + urlencode(dict(query=query, fmt="json", limit=5))
    results = json.loads(_get(url, 512 * 1024))
    for group in results.get("release-groups", []):
        if _normalize(group["title"]) != _normalize(album):
            continue
        credits = group.get("artist-credit", [])
        names = [c.get("name", "") for c in credits]
        names.extend(c.get("artist", {}).get("name", "") for c in credits)
        names.append("".join(c.get("name", "") + c.get("joinphrase", "") for c in credits))
        if _normalize(artist) in map(_normalize, names):
            mbid = UUID(group["id"])
            return _get(f"https://coverartarchive.org/release-group/{mbid}/front-500", MAX_BYTES)


def _online(artist, album):
    global _next_lookup
    for value in (artist, album):
        if not value or len(value) > 160 or _normalize(value) in {"", "unknown", "unknownartist", "unknownalbum"}:
            return ""
        if re.search(r"[/\\@\x00-\x1f]|(?:pass(?:word)?|token|secret)\s*[:=]", value, re.I):
            return ""
    dest = _cache_file("album", _normalize(artist), _normalize(album))
    miss = dest.with_suffix(".miss")
    with _online_lock:
        if dest.is_file():
            return str(dest)
        if miss.is_file() and time.time() < miss.stat().st_mtime + 3600:
            return ""
        time.sleep(max(0, _next_lookup - time.monotonic()))
        _next_lookup = time.monotonic() + 1.2
        try:
            result = _thumbnail(_lookup(artist, album), dest)
            if result:
                return result
        except Exception:
            pass
        miss.touch()
    return ""


def resolve(path: str, artist: str, album: str, online=True) -> str:
    """Return a local thumbnail name or an empty string on a miss."""
    try:
        track = Path(path)
        if not track.is_absolute() or track.is_symlink() or not track.is_file():
            return ""
        CACHE.mkdir(parents=True, exist_ok=True, mode=0o700)
        found = _local(track, embedded=True)
        if found:
            return found
        for cover in _adjacent(track, album or ""):
            found = _local(cover)
            if found:
                return found
        return _online(artist, album) if online else ""
    except (OSError, ValueError, TypeError):
        return ""
