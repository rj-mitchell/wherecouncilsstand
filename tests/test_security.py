"""The security headers, security.txt, SECURITY.md, and the checks that the tests hold no real person's address or
name (the charity's privacy plan of December 2026, Part C, items 5, 6 and 7; docs/DECISIONS.md, 59)."""

from __future__ import annotations

import importlib.util
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_measure import TAG, a_dist, finished
from test_pipeline import settings  # noqa: F401 - the fixture

from councils.api import measure
from councils.api.app import create_app
from councils.state import open_state

REPO = Path(__file__).resolve().parents[1]
DOMAIN = "wherecouncilsstand.com"


def script(name: str):
    spec = importlib.util.spec_from_file_location(name, REPO / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def a_site(settings, dist: Path, ads: dict | None = None) -> TestClient:  # noqa: F811
    settings.raw.setdefault("paths", {})["web_dist"] = str(dist)
    if ads is not None:
        settings.raw["ads"] = ads
    return TestClient(create_app(settings, state=open_state(settings)))


def policy_of(response) -> dict[str, str]:
    return dict(d.split(" ", 1) for d in response.headers["content-security-policy"].split("; "))


# ---------- the headers ----------


def test_the_app_sends_the_familys_security_headers_on_every_answer(settings, tmp_path):  # noqa: F811
    """On the server the front door sets them for every site (Where MPs Stand's deploy/Caddyfile), in place of the
    site's own. Run without it, the app sends the same set: the family's policy, nosniff, the referrer policy and a
    permissions policy that turns off what no page uses. Before the privacy plan it sent no content security
    policy of its own, and its permissions policy left payment and USB as they were."""
    c = a_site(settings, a_dist(tmp_path, notice=None))
    for path in ("/", "/about", "/api/health", "/api/status", "/no-such-page", "/sitemap.xml"):
        r = c.get(path)
        policy = policy_of(r)
        assert policy["default-src"] == "'self'", path
        assert policy["object-src"] == "'none'" and policy["base-uri"] == "'none'", path
        assert policy["style-src"] == "'self'", path          # no 'unsafe-inline' (XF-07; decision 62)
        assert policy["form-action"] == "'self'" and policy["frame-ancestors"] == "'none'", path
        assert "*" not in r.headers["content-security-policy"] and "https://" not in r.headers["content-security-policy"]
        assert r.headers["x-content-type-options"] == "nosniff", path
        assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin", path
        assert r.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=(), payment=(), usb=()", path
        assert r.headers["x-frame-options"] == "DENY", path          # as before: nothing it had is weakened
        # told to use HTTPS only over HTTPS (RFC 6797): the test client asks over plain HTTP
        assert "strict-transport-security" not in r.headers, path
    assert r.headers["content-security-policy"] == measure.FRONT_DOOR_CSP
    secure = TestClient(c.app, base_url="https://testserver").get("/api/health")
    assert secure.headers["strict-transport-security"] == "max-age=31536000"      # a year, and no preload


def test_while_measuring_the_policy_adds_exactly_the_kits_hosts(settings, tmp_path, monkeypatch):  # noqa: F811
    """The family kit's measure-csp.json is the list (web/public/family, copied into the build): each host is added
    to the directive of its name, and nothing else changes."""
    kit = json.loads((REPO / "web" / "public" / "family" / "measure-csp.json").read_text(encoding="utf-8"))
    hosts = {name: value for name, value in kit.items() if isinstance(value, list)}
    c = a_site(settings, a_dist(tmp_path, notice=finished()), {"measurement": True, "tag": TAG})
    measured, plain = policy_of(c.get("/")), dict(d.split(" ", 1) for d in measure.FRONT_DOOR_CSP.split("; "))
    assert set(measured) == set(plain) | set(hosts)
    for name, value in measured.items():
        assert value == " ".join([plain.get(name, "'self'"), *hosts.get(name, [])]), name
    assert measured["script-src"].split()[:2] == ["'self'", "https://www.googletagmanager.com"]
    assert "'unsafe-inline'" not in measured["script-src"] and "*" not in " ".join(measured.values())
    # no list of the kit's hosts anywhere: the site will not start measuring
    monkeypatch.setattr(measure, "REPO_ROOT", tmp_path / "nowhere")
    with pytest.raises(RuntimeError, match="measure-csp.json"):
        measure.kit_hosts(tmp_path / "dist")


# ---------- security.txt and SECURITY.md ----------


def test_security_txt_is_the_sites_own_and_is_not_about_to_expire():
    """RFC 9116, at web/public/.well-known/security.txt, which the build copies and the site serves. The charity's
    nightly check warns 60 days before Expires; this fails once it has passed."""
    text = (REPO / "web" / "public" / ".well-known" / "security.txt").read_text()
    fields = dict(re.findall(r"^([A-Za-z-]+): (.+)$", text, flags=re.M))
    assert fields["Contact"] == f"mailto:admin@{DOMAIN}"
    assert fields["Canonical"] == f"https://{DOMAIN}/.well-known/security.txt"
    assert fields["Preferred-Languages"] == "en"
    assert fields["Policy"] == "https://github.com/rj-mitchell/wherecouncilsstand/blob/main/SECURITY.md"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00Z", fields["Expires"])
    expires = datetime.fromisoformat(fields["Expires"].replace("Z", "+00:00"))
    assert expires > datetime.now(UTC), "security.txt has expired: set Expires a year ahead and publish the site"
    assert expires < datetime.now(UTC) + timedelta(days=400)  # never more than about a year ahead (RFC 9116)
    assert len(re.findall(r"^Expires:", text, flags=re.M)) == 1
    assert text.splitlines()[:2] == [
        f"# How to report a security problem with {DOMAIN} (RFC 9116).",
        "# Please write before making anything public. We acknowledge within 5 working days."]


def test_the_running_site_serves_security_txt_as_plain_text(settings, tmp_path):  # noqa: F811
    """At /.well-known/security.txt, from the built site (the web build copies web/public into it): the file as it
    is, as text/plain. A build without it answers 404, never another page."""
    dist = a_dist(tmp_path, notice=None)
    assert a_site(settings, dist).get("/.well-known/security.txt").status_code == 404
    (dist / ".well-known").mkdir()
    source = (REPO / "web" / "public" / ".well-known" / "security.txt").read_bytes()
    (dist / ".well-known" / "security.txt").write_bytes(source)
    c = a_site(settings, dist)
    answer = c.get("/.well-known/security.txt")
    assert answer.status_code == 200 and answer.content == source
    assert answer.headers["content-type"] == "text/plain; charset=utf-8"
    assert f"Contact: mailto:admin@{DOMAIN}" in answer.text and "Expires: 2027-12-05T00:00:00Z" in answer.text
    assert c.head("/.well-known/security.txt").status_code == 200
    assert c.get("/.well-known/other.txt").status_code == 404 and c.get("/.well-known").status_code == 404
    # the web build's configuration has no setting that would leave the folder out (Vite copies web/public whole)
    assert "publicDir" not in (REPO / "web" / "vite.config.ts").read_text()


def test_security_md_says_how_to_report_privately_and_puts_the_removal_of_names_first():
    text = (REPO / "SECURITY.md").read_text()
    words = " ".join(text.split())
    assert f"Email admin@{DOMAIN}." in words and "Please do not open a public issue" in words
    assert "We acknowledge a report within 5 working days." in words
    counts = text[text.index("## What counts"):text.index("## What the site keeps")]
    first = " ".join(counts.split("\n- ")[1].split())
    assert first.startswith("A way round the removal of private people's names")
    assert f'[Corrections page](https://{DOMAIN}/corrections) ("Remove a private person\'s details")' in first
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text()
    assert "gitleaks" in ci and "sha256sum --check" in ci and "python3 scripts/check_fixtures.py" in ci
    assert "uv run python scripts/check_names.py" in ci and "bash scripts/measure-ci.sh" in ci


# ---------- what the tests themselves hold ----------


def test_the_tests_hold_no_email_address_that_could_be_a_real_persons():
    """scripts/check_fixtures.py, which CI's "secrets" job runs: here too, so it is run with the tests."""
    check = script("check_fixtures")
    assert check.found(check.tracked(), check.allow_list()) == []
    assert check.allowed_domain("example.org") and check.allowed_domain("member.example")
    assert check.allowed_domain(DOMAIN) and not check.allowed_domain("barnsley.gov.uk")
    assert not check.allowed_domain("example.org.uk") and not check.allowed_domain("gmail.com")
    # (put together here, so that this file holds no address the check itself would stop at)
    (found,) = check.ADDRESS.findall("write to Someone.Real@" + "parliament.uk. Thanks")
    assert found == ("Someone.Real", "parliament.uk")
    assert check.ADDRESS.findall("uses: actions/checkout@v4 and pkg@2.0.1") == []


def test_no_tracked_file_holds_a_gmail_address():
    """The charity's operations mailbox is at Google. Its address is in the server's mail settings and the
    charity's own operations notes, never in this repository, which is public (the owner, 6 December 2026;
    docs/DECISIONS.md, 60). The privacy notice names the service, "the charity's email account at Google (Gmail)",
    which is not an address."""
    import subprocess

    tracked = subprocess.run(["git", "-C", str(REPO), "grep", "-l", "-I", "-i", "-E", r"[a-z0-9._-]+@gmail\.com"],
                             capture_output=True, text=True).stdout.split()
    assert tracked == []
    assert "the server emails the charity's operations mailbox" in " ".join(
        (REPO / "docs" / "OPERATIONS.md").read_text().split())
    assert "charity’s email account at Google (Gmail)" in (REPO / "web" / "privacy.html").read_text()


def test_the_tests_name_nobody_from_real_minutes_but_councillors():
    """scripts/check_names.py, which CI's "secrets" job runs: every name-shaped piece of the fixtures, the recorded
    answers and the tests is on the reviewed list (scripts/fixture-names.txt), as a councillor, as invented or as
    not a name."""
    check = script("check_names")
    assert check.problems() == []
    listed = check.reviewed()
    assert listed["unread"] and all(note for note in listed["unread"].values())      # each says how it was checked
    assert not set(listed["councillor"]) & set(listed["invented"])


def test_the_names_check_catches_a_new_name_however_a_fixture_gives_it(tmp_path):
    """A name the site's own rules would remove; a name alone on a line or in a cell, as attendance lists give
    them; an attendee in a Modern.gov meeting's record; an author in a PDF's details. And what it lets pass: a name
    the text styles as a councillor's, and one on the list, whole or by its surname."""
    check = script("check_names")
    listed = {"councillor": {"Ann Other": ""}, "invented": {"Jo Bloggs": ""}, "not-a-name": {"Agenda": ""},
              "unread": {"old/": "a made-up index"}}
    minutes = tmp_path / "minutes.txt"
    minutes.write_text("Officers present\nJane Newperson\nM Newclerk\nMr K Newname asked about bins.\n"
                       "Councillor Pat Kept moved the motion. Ms Other seconded. Jo Bloggs spoke.\nAgenda Contents\n")
    meeting = tmp_path / "meeting.xml"
    meeting.write_text('<meeting><attendee name="Councillor Carol Kept" roledescription="Committee Member"/>'
                       '<attendee name="Olive Newofficer" roledescription="Officer"/>'
                       "<minutes>&lt;p&gt;The Clerk, Mr P Hidden, read the notice.&lt;/p&gt;</minutes></meeting>")
    page = tmp_path / "page.html"
    page.write_text('<table><tr><td><a title="View Details of Nell Newmember">Nell Newmember</a></td></tr></table>'
                    "<!-- Amended by Dev Newcoder. -->")
    index = tmp_path / "old" / "data.lance"
    index.parent.mkdir()
    index.write_bytes(b"\x00\x01")
    unlisted = tmp_path / "picture.bin"
    unlisted.write_bytes(b"\x00\x01")
    found = check.problems([minutes, meeting, page, index, unlisted], listed, root=tmp_path)
    assert {(where, name) for where, name, _ in found} == {
        ("minutes.txt", "Jane Newperson"), ("minutes.txt", "M Newclerk"), ("minutes.txt", "Mr K Newname"),
        ("meeting.xml", "Olive Newofficer"), ("meeting.xml", "Mr P Hidden"),
        ("page.html", "Nell Newmember"), ("picture.bin", "")}
    assert check.known("Ms Bloggs", listed) and check.known("J Bloggs", listed) and check.known("Ann Other MBE", listed)
    assert not check.known("Jo Other", listed) and not check.known("J", listed)
    # the PDFs' own details: the authors now there are on the list as invented
    pdf = check.read(REPO / "tests" / "fixtures" / "coins" / "glasgow_minutes_19226.pdf")
    assert pdf[2] == ["Wells, Alice", "Wells, Alice"] and "M Hadlow (Clerk)" in pdf[0]
    assert "invented: Wells, Alice" in (REPO / "scripts" / "fixture-names.txt").read_text()
