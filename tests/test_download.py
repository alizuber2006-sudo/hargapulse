"""The downloader must skip finished files and cope with bad connections. No internet needed."""

import requests

from hargapulse import download as module
from hargapulse.config import months

GOOD = b"PAR1 pretend data PAR1"


class Reply:
    def __init__(self, body=b"", status=200):
        self.body, self.status_code = body, status

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def iter_content(self, _size):
        yield self.body


def pretend(monkeypatch, replies):
    """Hand out the given replies in order, and count the requests."""
    calls = []

    def get(url, **_):
        calls.append(url)
        reply = replies[min(len(calls), len(replies)) - 1]
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(module.requests, "get", get)
    return calls


def test_downloads_then_skips(monkeypatch, tmp_path):
    calls = pretend(monkeypatch, [Reply(GOOD)])
    assert module.download("month", tmp_path, wait=0) == "downloaded"
    assert module.download("month", tmp_path, wait=0) == "skipped"
    assert len(calls) == 1


def test_tries_again_after_failures(monkeypatch, tmp_path):
    pretend(monkeypatch, [requests.ConnectionError(), Reply(b"PAR1 cut of"), Reply(GOOD)])
    assert module.download("month", tmp_path, wait=0) == "downloaded"


def test_gives_up_and_leaves_no_broken_file(monkeypatch, tmp_path):
    pretend(monkeypatch, [Reply(status=500)])
    assert module.download("month", tmp_path, wait=0).startswith("failed")
    assert list(tmp_path.iterdir()) == []


def test_missing_file_is_not_retried(monkeypatch, tmp_path):
    calls = pretend(monkeypatch, [Reply(status=404)])
    assert "does not exist" in module.download("month", tmp_path, wait=0)
    assert len(calls) == 1


def test_a_cut_off_file_is_downloaded_again(monkeypatch, tmp_path):
    (tmp_path / "month.parquet").write_bytes(b"PAR1 cut off file")
    pretend(monkeypatch, [Reply(GOOD)])
    assert module.download("month", tmp_path, wait=0) == "downloaded"


def test_months():
    assert months("2025-11", "2026-02") == ["2025-11", "2025-12", "2026-01", "2026-02"]
