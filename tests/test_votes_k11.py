"""The parser fixes found by checking live votes against their minutes after the fifth set of fixes (the research plan's
K11; docs/DECISIONS.md, 80): a count printed after a list whose last name ends in a full stop, two members of one
surname told apart by their first names in brackets with nothing between them, a member's first name above their
surname in a table's cell, and a row of totals with "Total:" in every cell. Each text or table is the minutes' own,
from the council's own document, shortened where it says so, with its printed counts shortened with it. Lancaster's
site refuses the development machine, so its text is the vote's own excerpt. None of them may put a councillor on a
side the minutes don't (K2): a vote that can't be read with confidence is left out, and counted."""

from dataclasses import replace

from councils.parse import votes
from councils.parse.votes import Member


def members(*names: str) -> list[Member]:
    return [Member(n, n, "Committee Member") for n in names]


def names(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.name)
    return out


# 1. A count printed after a list that ends in a full stop

DARLINGTON = (
    "At the request of 5 Members, a\nnamed vote took place on the Motion:\nFor the Motion\n– Councillors Bartch, Mrs. "
    "Culley,\nDulston, and Walters (4).\nAgainst the\nMotion – Councillors Ali, Allen,\nCoe, Toms, Wallis.\n(6).\n"
    "Abstain\n– Renton (1).\nRESOLVED – The motion was lost.")


def test_a_count_after_a_list_ending_in_a_full_stop_is_checked_darlington():
    # E06000005:3024:13812:0: "Against the Motion – Councillors Ali, ..., Toms, Wallis. (23)" names 22; the count
    # began at the full stop, so it was never checked against the names, and the vote was shown 22 against. Shortened,
    # five named against and "(6)" printed
    m = members("Bartch", "Culley", "Dulston", "Walters", "Ali", "Allen", "Coe", "Toms", "Wallis", "Renton")
    found = votes.parse(DARLINGTON, m)
    assert {s: len(n) for s, n in names(found).items()} == {"for": 4, "against": 5, "abstain": 1}
    assert "(6)" in (votes.refusal(found) or "")
    # ... and a count that agrees passes
    found = votes.parse(DARLINGTON.replace("(6)", "(5)"), m)
    assert votes.refusal(found) is None


def test_a_count_after_a_list_ending_in_a_full_stop_tunbridge_wells_and_worcestershire():
    # E07000116:5380:36499:0, 44 named and "(45)" printed; E10000034:7515:30200:0, 38 named and "(37)". Shortened
    text = ("The Mayor took a recorded vote.\nMembers who voted for the motion: Allen, Atwood, Atkins,\nBailey, "
            "Wormington. (6).\nRESOLVED – that the Freedom of the Borough to be awarded")
    m = members("Allen", "Atwood", "Atkins", "Bailey", "Wormington")
    found = votes.parse(text, m)
    assert len(found) == 5
    assert "(6)" in (votes.refusal(found) or "")
    assert votes.refusal(votes.parse(text.replace("(6)", "(5)"), m)) is None
    text = ("On a named vote, the Motion was lost. Those in favour of the Motion were: Cllr Louis Stephen, Cllr Mel "
            "Allcott and Cllr Tom Wells. (3) Those against the Motion were: Cllr Alan Amos, Cllr Dave Aubrey, Cllr "
            "Richard Udall, and Cllr Rob Wharton. (3). Those abstaining were: Cllr Martin Allen (1)")
    m = members("Louis Stephen", "Mel Allcott", "Tom Wells", "Alan Amos", "Dave Aubrey", "Richard Udall",
                "Rob Wharton", "Martin Allen")
    found = votes.parse(text, m)
    assert {s: len(n) for s, n in names(found).items()} == {"for": 3, "against": 4, "abstain": 1}
    assert "(3)" in (votes.refusal(found) or "")


def test_a_paragraph_number_after_a_full_stop_is_still_no_count_where_the_heading_gives_one_kent():
    # decision 79's guard, with a full stop before the paragraph's number: "Abstain (2) ... Dr L Sullivan. (33)"
    text = ("the voting was as follows: For (2) Mr R Bird, Mr I Chittenden Against (1) Mr D Daley Abstain (2) "
            "Mr J Burden, Dr L Sullivan. (33) RESOLVED that Substantive Motion carried")
    found = votes.parse(text, members("R Bird", "I Chittenden", "D Daley", "J Burden", "L Sullivan"))
    assert {s: len(n) for s, n in names(found).items()} == {"for": 2, "against": 1, "abstain": 2}
    assert votes.refusal([replace(v, excerpt=text) for v in found]) is None


# 2. Two members of one surname, told apart by first names in brackets

LANCASTER = (
    "Following an animated debate a recorded vote was taken in relation to recommendations (2) to (4), in accordance "
    "with regulations and the Council's Constitution. For the proposition: Councillors Bannon, Blaikie, Jackson "
    "(Caroline), Jackson (Peter), Wild and Wilkinson.(6). Against the proposition: None. Abstentions: Councillors "
    "Ainscough, Armistead, Belcher, Black (Matthew) Black (Phillip), Bradley, Whitaker and Wood. (8). Resolved "
    "unanimously: (1) That Cabinet's recommendation to approve the council housing rent levels for 2026/27")


def test_two_members_of_one_surname_with_nothing_between_them_lancaster():
    # E07000121:8481:53074:0: "Black (Matthew) Black (Phillip)" was read as one name, 20 abstentions where the minutes
    # print (21). Shortened, from the vote's excerpt
    m = members("Bannon", "Blaikie", "Wild", "Wilkinson", "Ainscough", "Armistead", "Belcher", "Bradley", "Whitaker",
                "Wood")
    found = votes.parse(LANCASTER, m)
    assert names(found)["abstain"] == ["Ainscough", "Armistead", "Belcher", "Black (Matthew)", "Black (Phillip)",
                                       "Bradley", "Whitaker", "Wood"]
    assert names(found)["for"][2:4] == ["Jackson (Caroline)", "Jackson (Peter)"]
    assert votes.refusal(found) is None
    # a role in brackets after a name, then words in lower case, is still one member
    assert votes.split_names("The Mayor (Councillor Dean Fitzpatrick) in the chair") == ["The Mayor ( Dean Fitzpatrick)"]


# 3. A member's first name above their surname in a table's cell, and 4. "Total:" in every cell of the totals

VALE_POOL = [Member(str(i), f"Councillor {n}", "Committee Member") for i, n in enumerate(
    ("Jerry Avery", "Matthew Barber", "Paul Barrow", "Eric Batts", "Nathan Boyd", "Cheryl Briggs", "Simon Howell",
     "Ben Mabbett", "Eric de la Harpe", "Patrick O'Leary", "Helen Pighills", "Mike Pighills", "Elaine Ware"))]


def test_a_first_name_above_a_surname_and_total_in_every_cell_vale_of_white_horse():
    # E07000180:2847:32873:1: every name wrapped after its first name ("Cheryl" above "Briggs", "Patrick" above
    # "O’Leary"), each read as two names, and the totals row "Total: 23 | Total: 7 | Total: 0" not read, so not
    # checked: shown as 40 for and 12 against. Shortened
    table = [["For", "Against", "Abstentions"], ["Councillors", "Councillors", "Councillors"],
             ["Jerry Avery", "Matthew Barber", ""], ["Cheryl\nBriggs", "Nathan\nBoyd", ""],
             ["Eric de la\nHarpe", "Simon\nHowell", ""], ["Patrick\nO’Leary", "", ""], ["Helen\nPighills", "", ""],
             ["Mike\nPighills", "", ""], ["Total: 6", "Total: 3", "Total: 0"]]
    refused: list[str] = []
    found = votes.parse_tables([table], [], refused=refused, pool=VALE_POOL)
    assert names(found) == {"for": ["Jerry Avery", "Cheryl Briggs", "Eric de la Harpe", "Patrick O'Leary",
                                    "Helen Pighills", "Mike Pighills"],
                            "against": ["Matthew Barber", "Nathan Boyd", "Simon Howell"]}
    assert refused == []
    # with none of the members known, the names stay broken, and the table's own totals leave it out, counted
    assert votes.parse_tables([table], [], refused=refused) == []
    assert refused == [votes.TABLE_TOTALS]
    # ... and totals with "Total:" in every cell that disagree with the names leave it out too
    refused = []
    wrong = table[:-1] + [["Total: 7", "Total: 3", "Total: 0"]]
    assert votes.parse_tables([wrong], [], refused=refused, pool=VALE_POOL) == []
    assert refused == [votes.TABLE_TOTALS]


def test_one_wrapped_name_in_a_table_of_whole_names_vale_of_white_horse():
    # E07000180:2847:32873:0: "Patrick" above "O’Leary" in a table of names on one line each, read as 24 against
    # where the table's totals give 23. Shortened
    table = [["For", "Against", "Abstentions"], ["Councillors", "Councillors", "Councillors"],
             ["Matthew Barber", "Jerry Avery", ""], ["Eric Batts", "Paul Barrow", ""], ["", "Patrick\nO’Leary", ""],
             ["", "Helen Pighills", ""], ["Total: 2", "Total: 4", "Total: 0"]]
    found = votes.parse_tables([table], [], pool=VALE_POOL)
    assert names(found) == {"for": ["Matthew Barber", "Eric Batts"],
                            "against": ["Jerry Avery", "Paul Barrow", "Patrick O'Leary", "Helen Pighills"]}


def test_a_first_name_above_a_surname_is_joined_only_where_the_members_say_so():
    full = {"cheryl briggs", "patrick o'leary", "bethia thomas", "jo cox", "simon day"}
    # a word that is no member's surname, above one that is, or the two a member's name
    assert votes.split_names(votes._column_cell("Cheryl\nBriggs", full)) == ["Cheryl Briggs"]
    assert votes.split_names(votes._column_cell("Andrew\nBriggs", full)) == ["Andrew Briggs"]
    assert votes.split_names(votes._column_cell("Cheryl\nBriggs\nPatrick\nO’Leary", full)) == [
        "Cheryl Briggs", "Patrick O'Leary"]
    # two surnames one above the other stay two names: in capitals, or each a member's surname
    for cell in ("COX\nDAY", "Cox\nDay", "Thomas\nDay"):
        assert len(votes.split_names(votes._column_cell(cell, full))) == 2
    # a cell with a line of another shape, or an odd number of lines, is read as before
    assert votes.split_names(votes._column_cell("Briggs\nCheryl\nBriggs", full)) == ["Briggs", "Cheryl", "Briggs"]
    # ... and with no members known, as before
    assert votes.split_names(votes._column_cell("Cheryl\nBriggs")) == ["Cheryl", "Briggs"]
