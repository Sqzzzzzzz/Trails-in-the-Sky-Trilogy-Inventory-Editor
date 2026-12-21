"""Blocking GitHub release transport. UI workers verify the signature before downloading."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from http.client import HTTPException, HTTPResponse, HTTPSConnection
from pathlib import Path
from threading import Event
from time import monotonic
from urllib.parse import urlsplit

_PROJECT = "Trails-in-the-Sky-Trilogy-Inventory-Editor"
_REPO = f"Sqzzzzzzz/{_PROJECT}"
_CDN = "release-assets.githubusercontent.com"
_MAX_BINARY = 200 * 1024 * 1024
_MAX_JSON = 1024 * 1024
_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    size: int
    sha256: str
    signature: str


class UpdateError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _check(cancel: Event, deadline: float) -> None:
    if cancel.is_set():
        raise UpdateError("cancelled")
    if monotonic() > deadline:
        raise UpdateError("network")


@contextmanager
def _get(host: str, path: str) -> Iterator[HTTPResponse]:
    # HTTPSConnection uses the platform trust store and checks the hostname.
    # Redirects are handled explicitly below, never by a generic URL opener.
    conn = HTTPSConnection(host, timeout=12)
    try:
        conn.request("GET", path, headers={"User-Agent": _PROJECT})
        with conn.getresponse() as reply:
            yield reply
    finally:
        conn.close()


def _chunks(path: str, cancel: Event, *, binary_size: int = 0) -> Iterator[bytes]:
    deadline = monotonic() + (300 if binary_size else 25)
    host = "github.com" if binary_size else "api.github.com"
    limit = binary_size or _MAX_JSON
    try:
        for _ in range(2):
            _check(cancel, deadline)
            with _get(host, path) as reply:
                _check(cancel, deadline)
                if host == "github.com" and reply.status == 302:
                    url = urlsplit(reply.getheader("Location", ""))
                    if url.scheme != "https" or url.netloc != _CDN or not url.path.startswith("/"):
                        raise UpdateError("invalid")
                    host = _CDN
                    path = url.path + ("?" + url.query if url.query else "")
                    continue
                if reply.status != 200:
                    raise UpdateError("network")
                length = reply.getheader("Content-Length")
                if length is not None and (
                    not re.fullmatch("[0-9]{1,10}", length)
                    or int(length) > limit
                    or (binary_size and int(length) != binary_size)
                ):
                    raise UpdateError("integrity" if binary_size else "invalid")
                total = 0
                while True:
                    _check(cancel, deadline)
                    chunk = reply.read1(128 * 1024)
                    _check(cancel, deadline)
                    if not chunk:
                        if binary_size and total != binary_size:
                            raise UpdateError("integrity")
                        if length is not None and total != int(length):
                            raise UpdateError("network")
                        return
                    total += len(chunk)
                    if total > limit:
                        raise UpdateError("integrity" if binary_size else "invalid")
                    yield chunk
    except (HTTPException, OSError, ValueError) as exc:
        raise UpdateError("cancelled" if cancel.is_set() else "network") from exc


def _asset_path(version: str) -> str:
    return f"/{_REPO}/releases/download/v{version}/{_PROJECT}-v{version}-x64.exe"


def _number(version: str) -> tuple[int, ...]:
    if not isinstance(version, str) or not _VERSION.fullmatch(version):
        raise UpdateError("invalid")
    return tuple(map(int, version.split(".")))


def _parse(data: dict, current: str) -> Release | None:
    tag = data["tag_name"]
    if data["draft"] is not False or data["prerelease"] is not False or not isinstance(tag, str):
        raise UpdateError("invalid")
    if not tag.startswith("v"):
        raise UpdateError("invalid")
    version = tag[1:]
    if _number(version) <= _number(current):
        return None

    path = _asset_path(version)
    assets = data["assets"]
    if not isinstance(assets, list):
        raise UpdateError("invalid")
    (asset,) = [a for a in assets if a["name"] == path.rsplit("/", 1)[1]]
    size = asset["size"]
    digest = asset["digest"]
    if (
        asset["browser_download_url"] != "https://github.com" + path
        or asset["state"] != "uploaded"
        or type(size) is not int
        or not 0 < size <= _MAX_BINARY
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
    ):
        raise UpdateError("invalid")
    body = data["body"]
    if not isinstance(body, str):
        raise UpdateError("invalid")
    notes, _, line = body.replace("\r\n", "\n").rstrip().rpartition("\n")
    match = re.fullmatch(r"<!-- sky-signature:([A-Za-z0-9+/]{86}==) -->", line)
    if not notes.strip() or not match or "<!-- sky-signature:" in notes:
        raise UpdateError("invalid")
    signature = match[1]
    if base64.b64encode(base64.b64decode(signature)).decode() != signature:
        raise UpdateError("invalid")
    notes.encode("utf-8")  # Reject unpaired UTF-16 surrogates from escaped JSON.
    return Release(version, notes.strip(), size, digest[7:], signature)


def check_latest(current: str, cancel: Event) -> Release | None:
    payload = b"".join(_chunks(f"/repos/{_REPO}/releases/latest", cancel))
    try:
        return _parse(json.loads(payload.decode("utf-8")), current)
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        raise UpdateError("invalid") from exc


def download(
    release: Release, destination: Path, cancel: Event, progress: Callable[[int], None]
) -> os.stat_result:
    """Write to a fresh path only. The caller must authenticate release before use."""
    _number(release.version)
    if type(release.size) is not int or not 0 < release.size <= _MAX_BINARY:
        raise UpdateError("invalid")
    if cancel.is_set():
        raise UpdateError("cancelled")
    digest = hashlib.sha256()
    received = percent = 0
    identity = None
    try:
        try:
            with destination.open("xb") as output:
                identity = os.fstat(output.fileno())
                for block in _chunks(_asset_path(release.version), cancel, binary_size=release.size):
                    output.write(block)
                    digest.update(block)
                    received += len(block)
                    new_percent = received * 100 // release.size
                    if new_percent != percent:
                        progress(received)
                        percent = new_percent
                if received != release.size or digest.hexdigest() != release.sha256:
                    raise UpdateError("integrity")
                output.flush()
                os.fsync(output.fileno())
            if cancel.is_set():
                raise UpdateError("cancelled")
            if not os.path.samestat(identity, destination.lstat()):
                raise UpdateError("write")
            return identity
        except BaseException:
            with suppress(FileNotFoundError):
                if identity is not None and os.path.samestat(identity, destination.lstat()):
                    destination.unlink()
            raise
    except OSError as exc:
        raise UpdateError("write") from exc
