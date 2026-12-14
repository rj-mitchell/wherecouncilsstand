"""The parser fix found by checking the votes the nightly update read again after the sixth set of fixes (the research
plan's K12; docs/DECISIONS.md, 82): a table of members' marks whose rows are set half a column out from its heading,
and the counts given in a table of their own after it. The layout is Barnet's own (E09000003:10237:33699, budget
council of 2 March 2021), shortened, with made-up members in place of its councillors. None of it may put a
councillor on a side the minutes don't (K2): a table that can't be read with confidence is left out, and counted."""

from councils.parse import votes
from councils.parse.minutes import tables, vote_tables

HEAD = ('<tr><td colspan="3">Councillor</td><td colspan="2">For</td><td colspan="2">Against</td>'
        '<td colspan="2">Not Voting</td><td colspan="2">Absent</td></tr>')


def row(n: int, first: str, last: str, column: int) -> str:
    """A member's row as Barnet sets it out: their number, first name and surname, then a cell of one column and
    three of two, half a column to the left of the heading's, and an empty one to end it; the mark in the ``column``th
    of the four (0: for, 1: against, 2: not voting, 3: absent)."""
    marks = ["x" if i == column else "" for i in range(4)]
    return (f"<tr><td>{n}.</td><td>{first}</td><td>{last.upper()}</td><td>{marks[0]}</td>"
            f'<td colspan="2">{marks[1]}</td><td colspan="2">{marks[2]}</td><td colspan="2">{marks[3]}</td>'
            "<td></td></tr>")


MEMBERS = [("Ann", "Archer", 0), ("Ben", "Baker", 0), ("Cara", "Cotter", 1), ("Dev", "Dunmore", 1),
           ("Eve", "Elmhurst", 1), ("Finn", "Fairley", 2), ("Gus", "Garrow", 3)]


def barnet(counts: tuple[int, int] | None = (2, 3)) -> str:
    html = "<table>" + HEAD + "".join(row(i + 1, *m) for i, m in enumerate(MEMBERS)) + "</table>"
    if counts:
        html += (f"<table><tr><td>For</td><td>{counts[0]}</td></tr><tr><td>Against</td><td>{counts[1]}</td></tr>"
                 "<tr><td>Abstain</td><td>0</td></tr><tr><td>Absent</td><td>1</td></tr>"
                 f"<tr><td>Total</td><td>{counts[0] + counts[1] + 1}</td></tr></table>")
    return html


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.name.split()[-1].title())
    return out


def test_a_mark_half_under_two_headings_is_under_the_one_at_its_place_in_the_row_barnet():
    # E09000003:10237:33699:0: the marks against lie in columns 4 and 5, under the second half of "For" (3 and 4)
    # and the first of "Against" (5 and 6); they were read as for, and the vote shown 59 for and none against, where
    # the minutes give 22 for and 37 against. The second cell after the name is under the second heading
    found = votes.parse_tables(vote_tables(barnet(None)), [])
    assert sides(found) == {"for": ["Archer", "Baker"], "against": ["Cotter", "Dunmore", "Elmhurst"]}
    # a mark under "Not Voting" or "Absent" is no vote
    assert "Fairley" not in str(found) and "Garrow" not in str(found)
    # the cell keeps its own columns: the mark goes where the two overlap
    assert tables(barnet(None))[0][3][:7] == ["3.", "Cara", "COTTER", "", "", "x", ""]


def test_the_counts_in_a_table_after_it_are_its_totals_barnet():
    # Barnet gives each vote's counts in a table of their own after its table of marks: "For | 22", "Against | 37",
    # "Abstain | 0", "Absent | 3", "Total | 62". They must agree with the marks read
    refused: list[str] = []
    assert len(votes.parse_tables(vote_tables(barnet((2, 3))), [], refused=refused)) == 5
    assert refused == []
    refused = []
    assert votes.parse_tables(vote_tables(barnet((3, 2))), [], refused=refused) == []
    assert refused == [votes.TABLE_TOTALS]


def test_the_counts_catch_marks_read_a_column_out():
    # the safeguard on its own: the table read as it was before, each mark at its cell's first column, is refused by
    # its counts, never shown
    import councils.parse.minutes as minutes

    placed = minutes._under
    minutes._under = lambda cells, head: list(cells)
    try:
        refused: list[str] = []
        assert votes.parse_tables(vote_tables(barnet((2, 3))), [], refused=refused) == []
        assert refused == [votes.TABLE_TOTALS]
    finally:
        minutes._under = placed


def test_a_count_for_a_side_with_no_column_leaves_the_others_checked():
    # E09000003:10237:33699:1: "Abstain | 22" under a table whose column is "Not Voting": for and against are checked
    table = vote_tables(barnet(None))[0]
    assert votes.totals_row(table, {"for": 2, "against": 3, "abstain": 22})[:7] == ["Total", "", "", "2", "", "3", ""]


def test_a_mark_whose_place_in_the_row_is_under_neither_heading_leaves_the_table_out():
    # a mark in a cell over "Against" and "Not Voting" (columns 6 and 7) that is the row's fourth cell, whose heading
    # is "Absent": which side it is can't be told, so the table is not read
    odd = ('<tr><td>8.</td><td>Hal</td><td>HOLLOWAY</td><td></td><td></td><td></td><td colspan="2">x</td>'
           "<td></td></tr>")
    html = barnet(None).replace("</table>", odd + "</table>", 1)
    assert tables(html) == []
    assert vote_tables(html) == []


def test_a_table_of_counts_is_not_read_after_any_other_table():
    # counts after a table that is no vote's are not a vote's totals, and are no vote themselves
    html = ("<table><tr><td>Item</td><td>Cost</td></tr><tr><td>Hall hire</td><td>40</td></tr></table>"
            "<table><tr><td>For</td><td>2</td></tr><tr><td>Against</td><td>3</td></tr></table>")
    assert vote_tables(html) == []
    assert votes.count_label("Not Voting:") == "other" and votes.count_label("Councillor") is None


# Found when the nightly update read every council again with the fixes above (K12's second part): each layout is
# the council's own, shortened, with made-up members

def test_a_members_row_with_two_votes_as_words_is_no_heading_ashfield():
    # E07000170:3876:7927:0: "John Baird | For | David Martin | For" has two sides' words, but names too: it is no
    # heading row, so the title "Councillor:" over two columns above it is not set out under it, and the table is read
    # as before, not left out
    html = ('<table><tr><td colspan="4">Voting Results</td></tr>'
            '<tr><td colspan="2">Councillor:</td><td colspan="2">Councillor:</td></tr>'
            "<tr><td>Ann Archer</td><td>For</td><td>Ben Baker</td><td>For</td></tr>"
            "<tr><td>Cara Cotter</td><td>For</td><td>Dev Dunmore</td><td>Against</td></tr>"
            "<tr><td>Eve Elmhurst</td><td>For</td><td>Finn Fairley</td><td>Absent</td></tr></table>")
    found = votes.parse_tables(vote_tables(html), [])
    assert {s: len(n) for s, n in sides(found).items()} == {"for": 4, "against": 1}


def test_a_title_over_a_headings_columns_is_left_as_it_is_cambridgeshire_and_peterborough():
    # E47000008:148:658: "RECOMMENDATION F" over "For | Against | Abstain" is above the heading row, not under it
    html = ('<table><tr><td></td><td colspan="3">RECOMMENDATION F</td></tr>'
            "<tr><td></td><td>For</td><td>Against</td><td>Abstain</td></tr>"
            "<tr><td>Councillor Ann Archer</td><td>X</td><td></td><td></td></tr>"
            "<tr><td>Councillor Ben Baker</td><td></td><td>X</td><td></td></tr>"
            "<tr><td>Councillor Cara Cotter</td><td>X</td><td></td><td></td></tr></table>")
    assert len(tables(html)) == 1
    assert sides(votes.parse_tables(vote_tables(html), [])) == {"for": ["Archer", "Cotter"], "against": ["Baker"]}


def test_not_present_across_the_sides_columns_is_no_vote_brighton_and_hove():
    # E06000043:9562:75779:0: "Not present" over For, Against and Abstain was read as a vote for, under the first of
    # them: 20 for where the minutes give 14. It is no vote, and the rest of the row is read
    head = "<tr><td></td><td></td><td>For</td><td>Against</td><td>Abstain</td></tr>"
    rows = ("<tr><td>1</td><td>Archer</td><td>x</td><td></td><td></td></tr>"
            '<tr><td>2</td><td>Baker</td><td colspan="3">Not present</td></tr>'
            "<tr><td>3</td><td>Cotter</td><td></td><td>x</td><td></td></tr>"
            '<tr><td>4</td><td>Dunmore</td><td colspan="3">Apologies</td></tr>')
    found = votes.parse_tables(vote_tables("<table>" + head + rows + "</table>"), [])
    assert sides(found) == {"for": ["Archer"], "against": ["Cotter"]}
    assert votes.is_no_vote("Not Present") and not votes.is_no_vote("x")


def test_apologies_or_absent_in_a_sides_column_is_no_vote_breckland_and_torfaen():
    # E07000143:4458:30100:0 (Breckland, two members to a row) had "APOLOGIES" in three members' For cells, and
    # W06000020:5485:14774:0 (Torfaen) "absent" in three: each was read as a vote for (40 and 29 for, where Breckland's
    # marks give 37 and Torfaen's minutes 26). The words are no vote, in one column as across several
    head = "<tr><td>MEMBER</td><td>FOR</td><td>AGAINST</td><td>MEMBER</td><td>FOR</td><td>AGAINST</td></tr>"
    rows = ("<tr><td>Archer</td><td>X</td><td></td><td>Evans</td><td>X</td><td></td></tr>"
            "<tr><td>Clarke</td><td>APOLOGIES</td><td></td><td>Fenwick</td><td></td><td>X</td></tr>"
            "<tr><td>Dale</td><td>X</td><td></td><td>Gilbert</td><td>absent</td><td></td></tr>")
    more = ["Hale", "Irwin", "Jarvis", "Kemp", "Lowe", "Moss", "Noble", "Owen", "Pryce", "Quinn"]
    rows += "".join(f"<tr><td>{a}</td><td>X</td><td></td><td>{b}</td><td>X</td><td></td></tr>"
                    for a, b in zip(more[::2], more[1::2], strict=True))
    found = votes.parse_tables(vote_tables("<table>" + head + rows + "</table>"), [])
    got = sides(found)
    assert sorted(got["for"]) == sorted(["Archer", "Dale", "Evans", *more]) and got["against"] == ["Fenwick"]
    assert set(got) == {"for", "against"}
