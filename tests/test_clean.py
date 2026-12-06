"""Debris from PDFs taken out of the text, and extracts cut at a word (the audit of December 2026, WCS-03)."""

from councils import scrub, suppress
from councils.parse import declarations, votes
from councils.parse.clean import clean, clip
from councils.parse.votes import Member


def test_control_characters_and_unnamed_glyphs_are_taken_out():
    # Bolsover's minutes, as pdfminer read them
    assert clean("HYPER\u0002LOCAL NET ZERO INNOVATION PROGRAMME") == "HYPERLOCAL NET ZERO INNOVATION PROGRAMME"
    assert clean("(cid:0) Net zero by 2030\n(cid:0) Solar panels on the depot") == \
        "Net zero by 2030\nSolar panels on the depot"
    assert clean("the climate (cid:0) emergency") == "the climate emergency"
    assert clean("bin(cid:3)collections") == "bin collections"
    assert clean("end of the line (cid:12)(cid:13)\nnext") == "end of the line\nnext"
    # a tab and a new line stay; a page break or a carriage return is a new line
    assert clean("a\tb\nc\x0cd\r\ne\rf") == "a\tb\nc\nd\ne\nf"
    assert clean("") == "" and clean("Plain text, untouched.") == "Plain text, untouched."


def test_stored_text_is_served_clean():
    """Minutes stored before the change are cleaned as they are searched or shown."""
    none = suppress.Suppressions([])
    assert scrub.item_title("HYPER\u0002LOCAL NET ZERO INNOVATION PROGRAMME", set(), none, "E07000033") == \
        "HYPERLOCAL NET ZERO INNOVATION PROGRAMME"
    assert scrub.minutes_text("The council (cid:0) declared a climate\x07 emergency.", set(), none, "E07000033") == \
        "The council declared a climate emergency."


def test_an_extract_starts_and_ends_at_a_word():
    text = "The amendment was put. For: Councillors Chapman, Clarkson and Doyle. Against: Councillor Evans."
    at = text.index("apman")
    assert clip(text, at, len(text)) == "…Clarkson and Doyle. Against: Councillor Evans."
    assert clip(text, 0, text.index("Doyle") + 2) == "The amendment was put. For: Councillors Chapman, Clarkson and…"
    assert clip(text, 0, len(text)) == text
    assert clip(text, 0, 10_000, limit=30) == "The amendment was put. For:…"
    assert clip(text, at, at + 3) == ""          # nothing whole between the bounds


def test_a_named_vote_extract_is_cut_at_a_word():
    members = [Member(str(i), f"Councillor {n}", "Member") for i, n in
               enumerate(["Ann Chapman", "Bob Clarkson", "Cat Doyle", "Dan Evans", "Eve Fisher"], 1)]
    text = ("x" * 40 + " Background. " + "The report set out the proposals for the depot and the leisure centre. " * 4
            + "A recorded vote was taken. For the motion: Councillors Chapman, Clarkson and Doyle. Against the "
            "motion: Councillors Evans and Fisher. The motion was carried.")
    found = votes.parse(text, members)
    assert found
    excerpt = found[0].excerpt
    assert excerpt.startswith("…") and not excerpt[1].isspace()
    first = excerpt[1:].split()[0]
    assert first in text.split()                  # a whole word of the minutes, never part of one


def test_a_long_declaration_is_cut_at_a_word():
    members = [Member("1", "Councillor Ann Chapman", "Member")]
    text = ("Councillor Chapman declared a non-pecuniary interest in item 6 as " + "a member of the board of a "
            "local housing association that owns land beside the site " * 12 + "and left the meeting.")
    found = declarations.parse(text, members)
    assert found and len(found[0].excerpt) <= 601 and found[0].excerpt.endswith("…")
    assert found[0].excerpt[:-1].split()[-1] in text.split()
