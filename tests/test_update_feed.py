"""Network boundary tests use HTTPResponse and in-memory wire data instead of GitHub."""

import base64
import hashlib
import io
import json
from http.client import HTTPResponse
from threading import Event

import pytest

from sky_editor import update_feed as feed

REPO = "Sqzzzzzzz/Trails-in-the-Sky-Trilogy-Inventory-Editor"
NAME = "Trails-in-the-Sky-Trilogy-Inventory-Editor-v1.10.0-x64.exe"
PATH = f"/{REPO}/releases/download/v1.10.0/{NAME}"
CDN = (
    "https://release-assets.githubusercontent.com/github-production-release-asset/1494879538/id?sig=abc"
)
SIGNATURE = base64.b64encode(bytes(range(64))).decode()
PAYLOAD = b"MZ" + b"x" * 280_000
SHA = hashlib.sha256(PAYLOAD).hexdigest()


@pytest.fixture
def info():
    return {
        "tag_name": "v1.10.0",
        "draft": False,
        "prerelease": False,
        "body": "English\r\nРусский\r\n\r\n<!-- sky-signature:" + SIGNATURE + " -->\r\n",
        "assets": [
            {
                "name": NAME,
                "browser_download_url": "https://github.com" + PATH,
                "size": len(PAYLOAD),
                "digest": "sha256:" + SHA,
                "state": "uploaded",
            }
        ],
    }


@pytest.fixture
def release():
    return feed.Release("1.10.0", "English\nРусский", len(PAYLOAD), SHA, SIGNATURE)


def response(data=b"", *, code=200, headers=""):
    class Socket:
        def makefile(self, mode):
            return io.BytesIO(f"HTTP/1.1 {code} Test\r\n{headers}\r\n".encode() + data)

    res = HTTPResponse(Socket())
    res.begin()
    return res


@pytest.fixture
def wire(monkeypatch):
    queue, requests = [], []

    class Connection:
        def __init__(self, host, *, timeout):
            assert 0 < timeout <= 20
            self.host = host

        def request(self, method, path, headers):
            assert method == "GET"
            assert "User-Agent" in headers and "Authorization" not in headers
            requests.append((self.host, path))

        def getresponse(self):
            reply = queue.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply

        def close(self):
            pass

    monkeypatch.setattr(feed, "HTTPSConnection", Connection)
    return queue, requests


def test_numeric_release_reads_bilingual_notes_and_signature(wire, info, release):
    queue, requests = wire
    queue.append(response(json.dumps(info).encode()))
    assert feed.check_latest("1.9.9", Event()) == release
    assert requests == [("api.github.com", f"/repos/{REPO}/releases/latest")]


@pytest.mark.parametrize("tag", ["v1.0.3", "v1.1.0", "v0.9.99"])
def test_old_unsigned_releases_are_not_install_candidates(wire, info, tag):
    info.update(tag_name=tag, body="Older release")
    wire[0].append(response(json.dumps(info).encode()))
    assert feed.check_latest("1.1.0", Event()) is None


@pytest.mark.parametrize(
    "changes",
    [
        {"draft": True},
        {"prerelease": True},
        {"draft": 0},
        {"tag_name": "1.10.0"},
        {"tag_name": "v01.10.0"},
        {"tag_name": "v1.10.0-beta.1"},
        {"tag_name": "v1.10.0/../"},
        {"tag_name": None},
        {"body": None},
        {"body": "No signature"},
        {"body": "<!-- sky-signature:AAAA -->"},
        {"body": f"Notes\n<!-- sky-signature:{SIGNATURE} -->\nAdditional text"},
        {"assets": [{}]},
        {"assets": {}},
    ],
)
def test_incomplete_or_unstable_release_is_never_offered(wire, info, changes):
    info.update(changes)
    wire[0].append(response(json.dumps(info).encode()))
    with pytest.raises(feed.UpdateError, match="invalid"):
        feed.check_latest("1.0.3", Event())


@pytest.mark.parametrize(
    "changes",
    [
        {"name": NAME.upper()},
        {"browser_download_url": "https://github.com.example.com" + PATH},
        {"browser_download_url": "https://github.com" + PATH.replace("v1.10.0", "v1.0.3")},
        {"browser_download_url": "http://github.com" + PATH},
        {"size": True},
        {"size": 0},
        {"size": 2**40},
        {"digest": None},
        {"digest": "sha256:" + "g" * 64},
        {"state": "open"},
    ],
)
def test_reject_invalid_asset_metadata(wire, info, changes):
    info["assets"][0].update(changes)
    wire[0].append(response(json.dumps(info).encode()))
    with pytest.raises(feed.UpdateError, match="invalid"):
        feed.check_latest("1.0.3", Event())


def test_ambiguous_binary_is_not_offered(wire, info):
    info["assets"] *= 2
    wire[0].append(response(json.dumps(info).encode()))
    with pytest.raises(feed.UpdateError, match="invalid"):
        feed.check_latest("1.0.3", Event())


@pytest.mark.parametrize("data", [b"{}", b"{", b"\xff", b"[" * 10_000, b" " * 2_000_000])
def test_invalid_or_unbounded_json(wire, data):
    wire[0].append(response(data))
    with pytest.raises(feed.UpdateError, match="invalid"):
        feed.check_latest("1.0.3", Event())


@pytest.mark.parametrize(
    "reply",
    [
        TimeoutError(),
        response(code=403),
        response(code=503),
        response(code=302, headers=f"Location: {CDN}\r\n"),
    ],
)
def test_api_is_not_redirected_or_retried(wire, reply):
    wire[0].append(reply)
    with pytest.raises(feed.UpdateError, match="network"):
        feed.check_latest("1.0.3", Event())
    assert len(wire[1]) == 1


def test_download_follows_one_cdn_redirect_and_reports_progress(wire, release, tmp_path):
    queue, requests = wire
    queue.extend(
        [
            response(code=302, headers=f"Location: {CDN}\r\n"),
            response(PAYLOAD, headers=f"Content-Length: {len(PAYLOAD)}\r\n"),
        ]
    )
    out = tmp_path / "next.exe"
    progress = []
    feed.download(release, out, Event(), progress.append)
    assert requests == [
        ("github.com", PATH),
        (
            "release-assets.githubusercontent.com",
            "/github-production-release-asset/1494879538/id?sig=abc",
        ),
    ]
    assert progress[-1] == len(PAYLOAD)
    assert progress == sorted(set(progress))
    assert out.read_bytes() == PAYLOAD


@pytest.mark.parametrize(
    "url",
    [
        "https://other.invalid/example.exe",
        CDN.replace("https:", "http:"),
        CDN.replace(".com/", ".com.example.com/"),
        CDN.replace(".com/", ".com:8080/"),
        CDN.replace(".com/", ".com@example.com/"),
    ],
)
def test_invalid_redirect_never_receives_request(wire, release, tmp_path, url):
    wire[0].append(response(code=302, headers=f"Location: {url}\r\n"))
    out = tmp_path / "update.exe"
    with pytest.raises(feed.UpdateError, match="invalid"):
        feed.download(release, out, Event(), lambda x: None)
    assert not out.exists() and len(wire[1]) == 1


@pytest.mark.parametrize("data", [PAYLOAD[:-1], PAYLOAD + b"x", PAYLOAD[:-1] + b"z"])
def test_unverified_executable_not_kept(wire, release, tmp_path, data):
    wire[0].append(response(data))
    out = tmp_path / "update.exe"
    with pytest.raises(feed.UpdateError, match="integrity"):
        feed.download(release, out, Event(), lambda x: None)
    assert not out.exists()


def test_cancellation_removes_partial_download(wire, release, tmp_path):
    wire[0].append(response(PAYLOAD))
    cancel = Event()
    out = tmp_path / "update.exe"
    with pytest.raises(feed.UpdateError, match="cancelled"):
        feed.download(release, out, cancel, lambda x: cancel.set())
    assert not out.exists()
    with pytest.raises(feed.UpdateError, match="cancelled"):
        feed.check_latest("1.0.3", cancel)
    assert len(wire[1]) == 1


def test_destination_never_replaces_existing_file(wire, release, tmp_path):
    wire[0].append(response(PAYLOAD))
    out = tmp_path / "update.exe"
    out.write_bytes(b"keep")
    with pytest.raises(feed.UpdateError, match="write"):
        feed.download(release, out, Event(), lambda x: None)
    assert out.read_bytes() == b"keep"


def test_slow_download_still_times_out_and_cleans_up(wire, release, tmp_path, monkeypatch):
    wire[0].append(response(PAYLOAD))
    clock = [0]
    monkeypatch.setattr(feed, "monotonic", lambda: clock[0])
    out = tmp_path / "next.exe"
    with pytest.raises(feed.UpdateError, match="network"):
        feed.download(release, out, Event(), lambda x: clock.__setitem__(0, 3600))
    assert not out.exists()


def test_small_packets_do_not_flood_the_ui_thread(wire, release, tmp_path, monkeypatch):
    reply = response(PAYLOAD)
    original = reply.read1
    monkeypatch.setattr(reply, "read1", lambda size: original(min(256, size)))
    wire[0].append(reply)
    progress = []
    feed.download(release, tmp_path / "next.exe", Event(), progress.append)
    assert 1 < len(progress) <= 100
    assert progress[-1] == len(PAYLOAD)


def test_failed_flush_removes_only_the_new_file(wire, release, tmp_path, monkeypatch):
    def no_space(fd):
        raise OSError("no space")

    wire[0].append(response(PAYLOAD))
    monkeypatch.setattr(feed.os, "fsync", no_space)
    out = tmp_path / "next.exe"
    with pytest.raises(feed.UpdateError, match="write"):
        feed.download(release, out, Event(), lambda value: None)
    assert not out.exists()


def test_cleanup_does_not_remove_file_replaced_after_close(wire, release, tmp_path, monkeypatch):
    out = tmp_path / "next.exe"
    original = type(out).open

    class ReplacedOnClose(io.BufferedWriter):
        def close(self):
            if self.closed:
                return
            super().close()
            out.rename(tmp_path / "earlier")
            with original(out, "xb") as stream:
                stream.write(b"other")
            raise OSError("failure during close")

    wire[0].append(response(PAYLOAD))
    with monkeypatch.context() as patch:
        patch.setattr(type(out), "open", lambda p, m: ReplacedOnClose(original(p, m, buffering=0)))
        with pytest.raises(feed.UpdateError, match="write"):
            feed.download(release, out, Event(), lambda value: None)
    assert out.read_bytes() == b"other"


def test_cdn_may_not_redirect_again(wire, release, tmp_path):
    wire[0].extend(response(code=302, headers=f"Location: {CDN}\r\n") for _ in range(2))
    out = tmp_path / "next.exe"
    with pytest.raises(feed.UpdateError, match="network"):
        feed.download(release, out, Event(), lambda value: None)
    assert len(wire[1]) == 2 and not out.exists()


def test_invalid_content_length(wire, release, tmp_path):
    wire[0].append(response(PAYLOAD, headers="Content-Length: 999999999\r\n"))
    out = tmp_path / "next.exe"
    with pytest.raises(feed.UpdateError, match="integrity"):
        feed.download(release, out, Event(), lambda value: None)
    assert not out.exists()
