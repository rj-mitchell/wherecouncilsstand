"""Set before anything else is read: the owner's commands print plain text in these tests, on a developer's machine
as on GitHub Actions, where the colour codes Typer adds would split an option's name in a command's --help."""

import os

os.environ["_TYPER_FORCE_DISABLE_TERMINAL"] = "1"
os.environ["NO_COLOR"] = "1"


import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_published_corrections(request, monkeypatch):
    """The corrections the site made in its own code (config/corrections.toml, ``[[published]]``) are on every real
    corrections log. The tests of the log compare it with what a test put in the database, so they are left out here,
    except in a test that asks for them by taking the ``published`` fixture (tests/test_corrections_log.py)."""
    if "published" not in request.fixturenames:
        from councils import replies

        monkeypatch.setattr(replies, "published_corrections", lambda path=None: ())


@pytest.fixture
def published():
    """The corrections the site made in its own code, as the real log has them (see above)."""
    from councils import replies

    return replies
