"""A bot check served in a page's place is a refusal, never the page (sources/docsite.py). Tees Valley's site answered
a development machine's every request on 16 December 2026 with a page titled "One moment, please..." and status 200:
it was kept as the meetings page, read as one listing no meetings, and the authority loaded with none."""

import httpx
import pytest

from councils.config import load_settings
from councils.sources import docsite

PAGE = "https://example.org/meetings/cabinet-meetings-and-papers/"
CHECK = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf8"><title>One moment, please...</title></head>'
         '<body><div id="text">Please wait while your request is being verified...</div></body></html>')


def test_a_bot_check_page_is_a_refusal_and_is_not_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(docsite.robots, "allowed", lambda url, agent: True)
    monkeypatch.setattr(docsite.robots, "crawl_delay", lambda url, agent: 0.0)
    with docsite.Client(load_settings(), "E47000006") as client:
        client.http = httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, text=CHECK, headers={"content-type": "text/html; charset=utf-8"})))
        with pytest.raises(docsite.Refused):
            client.page(PAGE)
    assert not list((tmp_path / "raw").rglob("*.gz"))
