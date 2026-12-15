"""Public Minutes (sources/docsite.py, the "public-minutes" layout): a committee's meetings from its supplier's
service, each with its published minutes."""

import json
from datetime import date

import pytest

from councils.sources import docsite

SERVICE = "https://www.decisiontime.online/face"
LIST = f"{SERVICE}/getMeetings/abc123/def456/0/0/0"
SITE = "https://example.public-minutes.com"


def _meeting(day: str, title: str, minute: str | None, public: str = "1", key: str = "k1") -> dict:
    return {"meetingKey": key, "date": day, "time": "18:30:00", "title": title, "committeeName": "Council",
            "committeeKey": "def456", "publicStatus": public, "publicMinutes": "1" if minute else None,
            "publicMinuteID": minute}


def test_each_meeting_has_its_published_minutes_under_its_title_and_date():
    rows = [_meeting("2026-10-26", "Full Council Meeting (Officers)", "1615860", key="aa"),
            _meeting("2026-11-23", "Full Council Meeting", None, key="bb"),
            _meeting("2026-12-01", "Special (In Confidence) Council Meeting", "99", public="0", key="cc"),
            _meeting("not a date", "Full Council Meeting", "98", key="dd")]
    found = docsite.public_minutes_meetings(json.dumps(rows), LIST, SITE)
    assert [(m.date, m.url) for m in found] == [(date(2026, 10, 26), f"{SITE}/#aa"), (date(2026, 11, 23), f"{SITE}/#bb")]
    [doc] = found[0].documents
    assert doc.label == "Minutes of Full Council Meeting (Officers), 26 October 2026"
    assert doc.url == f"{SERVICE}/getDocument/abc123/1615860/pdf"
    assert found[1].documents == []                       # no minutes published yet
    assert docsite.choose_minutes(found[0], []) == [doc]


def test_a_special_meeting_the_same_day_keeps_its_own_minutes():
    rows = [_meeting("2025-09-09", "Full Council Meeting", "1", key="a"),
            _meeting("2025-09-09", "Special Council Meeting", "2", key="b")]
    listed = docsite.public_minutes_meetings(json.dumps(rows), LIST, SITE)
    day = listed[0]
    day.documents += listed[1].documents
    assert [d.url.split("/")[-2] for d in docsite.choose_minutes(day, [])] == ["1", "2"]


def test_only_a_public_minutes_list_is_read():
    with pytest.raises(docsite.SiteError, match="not a Public Minutes list"):
        docsite.public_minutes_meetings("[]", "https://example.org/meetings", SITE)
    with pytest.raises(docsite.SiteError, match="isn't JSON"):
        docsite.public_minutes_meetings("<html>", LIST, SITE)
