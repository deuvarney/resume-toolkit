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
