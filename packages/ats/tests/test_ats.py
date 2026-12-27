"""rtk-ats: URL parsing and board-name guesses (no network)."""

import pytest

from rtk_ats import AtsError, parse_url, slugs, strip_html


@pytest.mark.parametrize(
    "url, expected",
    [
        (
            "https://jobs.ashbyhq.com/acme/0b0e2f3a-1111-2222-3333-444455556666",
            ("ashby", "acme", "0b0e2f3a-1111-2222-3333-444455556666"),
        ),
        (
            "https://jobs.lever.co/acme/0b0e2f3a-1111-2222-3333-444455556666",
            ("lever", "acme", "0b0e2f3a-1111-2222-3333-444455556666"),
        ),
        ("https://job-boards.greenhouse.io/acme/jobs/8024110", ("greenhouse", "acme", "8024110")),
    ],
)
def test_parse_url(url, expected):
    assert parse_url(url) == expected


def test_parse_url_errors():
    with pytest.raises(AtsError, match="--board"):
        parse_url("https://www.acme.example/careers?gh_jid=123")
    assert parse_url("https://www.acme.example/careers?gh_jid=123", board="acme") == ("greenhouse", "acme", "123")
    with pytest.raises(AtsError, match="Workday"):
        parse_url("https://acme.wd5.myworkdayjobs.com/x")


def test_slugs_and_strip_html():
    assert slugs("Acme Labs, Inc.") == ["acmelabs", "acme-labs"] or slugs("Acme Labs, Inc.")[0].startswith("acme")
    assert strip_html("<p>Hi</p><ul><li>A</li></ul>") == ["Hi", "• A"]


def test_server_errors_are_not_cached(tmp_path, monkeypatch):
    """A 502 is passing: the next call asks again (and a retry can succeed); a 404 stays cached."""
    import io
    import urllib.error
    import urllib.request

    import rtk_ats

    answers = {"https://example.com/a": [502, 200], "https://example.com/gone": [404, 404]}
    calls = []

    class Resp:
        def __init__(self, status):
            self.status = status

        def read(self):
            return b"ok"

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=30):
        calls.append(req.full_url)
        status = answers[req.full_url].pop(0)
        if status >= 400:
            raise urllib.error.HTTPError(req.full_url, status, "err", {}, io.BytesIO(b""))
        return Resp(status)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(rtk_ats.time, "sleep", lambda s: None)
    http = rtk_ats.Http(10, tmp_path / "cache", delay=(1.0, 1.0))
    assert http.get("https://example.com/a")[0] == 502
    assert http.get("https://example.com/a") == (200, "ok")  # asked again, not replayed
    assert http.get("https://example.com/a") == (200, "ok")  # now from the cache
    assert http.get("https://example.com/gone")[0] == 404
    assert http.get("https://example.com/gone")[0] == 404
    assert calls == ["https://example.com/a", "https://example.com/a", "https://example.com/gone"]
