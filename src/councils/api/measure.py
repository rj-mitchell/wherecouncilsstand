"""Measurement for Google Ad Grants (docs/DECISIONS.md, 36; the charity's family/MEASUREMENT.md): built, and off.

The switch is ``[ads] measurement`` and ``tag`` in config/settings.toml (``COUNCILS_ADS_MEASUREMENT`` and
``COUNCILS_ADS_TAG`` in deploy/.env on the server). Off, as it ships, nothing here is used: the pages are sent as
they are built, and carry nothing of measurement but the family kit's inert ``data-wts-conversion`` marks. On, with a
valid tag, every page the server sends:

- loads the family kit's ``measure.js`` in its head, which shows the family's consent banner and loads the Google tag
  only if the reader accepts, and then sends only this site's conversions (``MEASURES``);
- has "Measurement choices" on a line of its own after the footer's notice, which opens the banner again (it is a
  control, not a page, so it is not one of the footer's six links);
- and /privacy is the measurement version of the notice, ``web/privacy-measurement.html``, never at an address of
  its own. The site refuses to start with it while it is still a draft (``NNNNNNN`` for the charity number, which is
  in the family kit's block ``web/privacy/measurement/controller.html`` that the notice includes, or "(draft" in
  its date; docs/DECISIONS.md, 61).

On the shared server the front door sets every site's security headers in place of the site's own, and must allow
the Google tag's hosts before the switch is turned on (docs/DEPLOY.md, "Measurement"). Run without the front door,
the app sends the same policy itself (``FRONT_DOOR_CSP``; api/app.py; docs/DECISIONS.md, 59), and while measuring
the same with exactly the hosts in the kit's ``measure-csp.json`` added (``policy``).
"""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

from councils.config import REPO_ROOT, Settings

# The conversions this site has, for measure.js (its banner names only these). This site offers no downloads, so it
# has no "download" (the charity's family/MEASUREMENT.md lists it for the briefing sites that have them).
MEASURES = "briefing_read source_opened donate_click report_sent"
PRIVACY = "/privacy"
# the measurement version of the privacy notice, as built (web/privacy-measurement.html)
NOTICE = "privacy-measurement"
CHOICES = "Measurement choices"
_TAG = re.compile(r"(?:AW|G|GT)-[A-Za-z0-9]+")
_UNFINISHED = re.compile(r"NNNNNNN|\(draft\b")
# the footer's notices (the family kit's footer.html, kit 2.5.0): "Measurement choices" is a further line after them
_LICENCE = re.compile(r'(<p class="wts-foot__notices">.*?</p>)', re.S)


# The content security policy the front door sends for this site (Where MPs Stand's deploy/Caddyfile, the snippet
# "other_site"): the family's set. The app sends the same when it is run without the front door. Since the audit of
# December 2026 (XF-07; decision 62) styles come only from the site's own files, with no 'unsafe-inline': a style
# set by script (React's style props) is allowed by any policy, and no page has a <style> element or a style
# attribute in what the server sends. base-uri is 'none': no page has a <base>.
FRONT_DOOR_CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; connect-src 'self'; "
                  "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
# the hosts the Google tag needs, as the family kit lists them (web/public/family, copied into the build)
KIT_HOSTS = "measure-csp.json"


def policy(kit: Path, base: str = FRONT_DOOR_CSP) -> str:
    """The front door's policy with the hosts in the kit's measure-csp.json (``kit``) added, each list to the
    directive of its name (a directive the policy lacks starts from 'self', as default-src gave it). The kit's
    list is read, never edited here: nothing but its hosts is added."""
    directives = [d.strip() for d in base.split(";") if d.strip()]
    for name, hosts in json.loads(kit.read_text(encoding="utf-8")).items():
        if not isinstance(hosts, list):
            continue
        at = next((i for i, d in enumerate(directives) if d.split()[0] == name), None)
        if at is None:
            directives.append(" ".join([name, "'self'", *hosts]))
        else:
            directives[at] = " ".join([directives[at], *hosts])
    return "; ".join(directives)


def kit_hosts(dist: Path) -> Path:
    """The kit's list of hosts: the built site's copy, or the repository's where the build has none."""
    for held in (dist / "family" / KIT_HOSTS, REPO_ROOT / "web" / "public" / "family" / KIT_HOSTS):
        if held.is_file():
            return held
    raise RuntimeError(f"[ads] measurement is on, but the built site has no family/{KIT_HOSTS}: build the pages "
                       "(web/, npm run build)")


def tag(settings: Settings) -> str:
    """The Google tag's ID when ``[ads] measurement`` is on with a valid tag, else "" (off)."""
    ads = settings.section("ads")
    value = str(ads.get("tag") or "").strip()
    return value if ads.get("measurement") and _TAG.fullmatch(value) else ""


def unfinished(notice: str) -> bool:
    """Whether the measurement notice is still a draft: the charity number or its date not yet filled in."""
    return bool(_UNFINISHED.search(notice))


def check_notice(dist: Path) -> None:
    """Refuse to measure without a finished measurement notice to serve at /privacy."""
    path = dist / f"{NOTICE}.html"
    if not path.is_file():
        raise RuntimeError(f"[ads] measurement is on, but there is no {path}: build the pages (web/, npm run build)")
    if unfinished(path.read_text(encoding="utf-8")):
        raise RuntimeError("[ads] measurement is on, but web/privacy-measurement.html isn't finished: sync the "
                           "family kit once it has the charity number for NNNNNNN (web/privacy), put in the date "
                           "the notice was last updated, then build the pages again")


def script(google_tag: str) -> str:
    """The family kit's consent banner and Google tag loader, for a page's head."""
    return (f'<script src="/family/measure.js" data-tag="{escape(google_tag)}" data-privacy="{PRIVACY}" '
            f'data-measures="{MEASURES}" defer></script>')


def choices() -> str:
    """"Measurement choices", which opens the banner again; without the script, a link to the notice's section."""
    return (f'<p class="wts-foot__notices measure-choices"><a href="{PRIVACY}#measurement" data-wts-measure-open>'
            f"{CHOICES}</a></p>")


def page(html: str, google_tag: str) -> str:
    """A page as the server sends it while measuring: the script in its head, and "Measurement choices" after the
    footer's notice."""
    if "</head>" in html and "/family/measure.js" not in html:
        html = html.replace("</head>", script(google_tag) + "\n  </head>", 1)
    footer = html.rfind('<footer class="site-footer">')
    if footer >= 0 and "data-wts-measure-open" not in html:
        html = html[:footer] + _LICENCE.sub(lambda m: m[1] + "\n    " + choices(), html[footer:], count=1)
    return html
