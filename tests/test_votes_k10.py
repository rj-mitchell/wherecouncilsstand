"""The parser fixes found by checking the live site after the fourth set of fixes (the research plan's K10;
docs/DECISIONS.md, 79): names wrapped over two lines of a table's cell, tables whose own totals disagree with the
names in them, a side's names running on into a column with no heading, a note in square brackets after a list, and
tables that give each member's vote as a word under its side's heading. Each text or table is the minutes' own, from
the council's own document, shortened where it says so, with its printed totals shortened with it. Coventry's and
Ipswich's sites refuse the development machine, so their layouts are as their votes' own pages show them. None of
them may put a councillor on a side the minutes don't (K2): a table that can't be read with confidence is left out,
and counted."""

from dataclasses import replace

from councils.parse import votes
from councils.parse.minutes import tables, vote_tables
from councils.parse.votes import Member


def members(*names: str) -> list[Member]:
    return [Member(n, n, "Committee Member") for n in names]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id or v.name)
    return out


def names(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.name)
    return out


# 1. A name wrapped over two lines of a cell is one name

def test_initials_on_a_line_of_their_own_are_part_of_the_name_after_them_broxtowe():
    # E07000172:206:225: "B C\nCarr", "S J\nCarr" and "L A\nLally" were each read as two names, the initials one and
    # the surname another; the fix of 9 December joined only a single initial. The minutes give 29, 5 and 4; the
    # table is shortened
    table = [["For", "Against", "Abstention"], ["E H Atherton", "B C\nCarr", "L A\nLally"],
             ["D Bagshaw", "S J\nCarr", "P\nLally"], ["M J Crow", "R D\nMacRae", ""],
             ["M Radulovic\nMBE", "", ""]]
    found = votes.parse_tables([table], [])
    assert names(found) == {"for": ["E H Atherton", "D Bagshaw", "M J Crow", "M Radulovic"],
                            "against": ["B C Carr", "S J Carr", "R D MacRae"], "abstain": ["L A Lally", "P Lally"]}
    # "D D\nPringle" (821:9932), and two members in one cell, each name wrapped (3975:12477)
    assert votes.split_names(votes._column_cell("D D\nPringle")) == ["D D Pringle"]
    assert votes.split_names(votes._column_cell("C M\nTideswell\nD K\nWatts")) == ["C M Tideswell", "D K Watts"]
    # ... but two surnames in capitals are two names, not initials and a name
    assert votes.split_names(votes._column_cell("COX\nDAY")) == ["COX", "DAY"]


def test_a_particle_on_a_line_of_its_own_is_part_of_the_name_kings_lynn():
    # E07000146:3854:22782:0: "M de\nWhalley" was read as "M de" and "Whalley", one abstainer more than the table's
    # totals of 9, 37 and 5; and "De\nWhalley" (5384:35225)
    assert votes.split_names(votes._column_cell("M de\nWhalley")) == ["M de Whalley"]
    assert votes.split_names(votes._column_cell("De\nWhalley")) == ["De Whalley"]


def test_a_title_and_initial_a_role_and_a_bracket_wrapped_over_lines_york():
    # E06000014: "Cllr D\nTaylor", "Cllr B\nBurton" (13928:67008), "Cllr Kallum\nTaylor" (12808:62018), "Lord\nMayor
    # (Cllr Orrell)" (10453:49696), "Cllr Looker\n(Lord\nMayor)" (12406:56774) and "Lord\nMayor\n(Cllr\nCullwick)"
    # (13928:67008) were each read as two names or more
    for cell, name in (("Cllr D\nTaylor", "D Taylor"), ("Cllr B\nBurton", "B Burton"),
                       ("Cllr Kallum\nTaylor", "Kallum Taylor"), ("Cllr Looker\n(Lord\nMayor)", "Looker (Lord Mayor)"),
                       ("Cllr\nCullwick (Lord Mayor)", "Cullwick (Lord Mayor)")):
        assert votes.split_names(votes._column_cell(cell)) == [name]
    for cell in ("Lord\nMayor (Cllr Orrell)", "Lord\nMayor\n(Cllr\nCullwick)", "Lord Mayor (Cllr\nCullwick)"):
        assert len(votes.split_names(votes._column_cell(cell))) == 1
    # the table of 19 July 2018, shortened: 3 for and 4 abstaining, as its totals say
    table = [["For", "Against", "Abstained"], ["Aspden", "", "N\nBarnes"], ["Ayre", "", "S\nBarnes"],
             ["K\nMyers", "", "D\nTaylor"], ["", "", "Lord\nMayor (Cllr Orrell)"], ["3", "", "4"]]
    m = [Member("1", "Nigel Ayre", ""), Member("2", "Andy D'Agorne", ""), Member("3", "Keith Orrell", "Lord Mayor"),
         Member("4", "Neil Barnes", ""), Member("5", "Sonja Barnes", ""), Member("6", "Ken Myers", ""),
         Member("7", "Dave Taylor", ""), Member("8", "Kallum Taylor", ""), Member("9", "Nick Aspden", "")]
    found = votes.parse_tables([table], m)
    assert sides(found) == {"for": ["9", "1", "6"], "abstain": ["4", "5", "7", "3"]}
    assert votes.Matcher(m).match("Kallum Taylor") == "8"


def test_initials_and_a_role_on_lines_of_their_own_coventry():
    # E08000026:12237:33127:2, as its page showed it: "AS" and "Khan", "Lord" and "Mayor", none of them matched
    assert votes.split_names(votes._column_cell("AS\nKhan")) == ["AS Khan"]
    assert votes.split_names(votes._column_cell("Lord\nMayor")) == ["Lord Mayor"]


def test_a_double_barrelled_surname_wrapped_without_its_hyphen_broxtowe():
    # E07000172:446:4931: "T Roberts\nThomson" (the minutes' HTML wraps the name there, and drops the hyphen) was read
    # as "T Roberts" and "Thomson", 39 for where the minutes list 38; joined only where a member's surname is the two
    # words
    table = [["For", "Against", "Abstain"], ["P Lally", "", ""], ["T Roberts\nThomson", "", ""]]
    pool = [Member("1", "Councillor Trish Roberts-Thomson", ""), Member("2", "Councillor Patrick Lally", "")]
    found = votes.parse_tables([table], [], pool=pool)
    assert names(found) == {"for": ["P Lally", "T Roberts-Thomson"]}
    assert votes.Matcher(pool).match("T Roberts-Thomson") == "1"
    # with a hyphen at the end of the line, it is one name whoever the members are
    assert votes.split_names(votes._column_cell("T Roberts-\nThomson")) == ["T Roberts-Thomson"]
    # ... and with no such member, two names as before
    assert names(votes.parse_tables([table], [], pool=pool[1:])) == {"for": ["P Lally", "T Roberts", "Thomson"]}


# 2. A table with a column per side is checked against its own totals

def test_a_column_table_whose_names_disagree_with_its_totals_is_left_out_and_counted_york():
    # E06000014:11122:54701:0: the table lists 16 councillors for and prints 17 under them; it was shown as 16 for
    table = [["For", "Against", "Abstained"], ["Cllr Barnes", "Cllr Aspden", "Cllr Carr"],
             ["Cllr Crawshaw", "Cllr Ayre", ""], ["Cllr Looker (Lord\nMayor)", "", ""], ["4", "2", "1"]]
    refused: list[str] = []
    assert votes.parse_tables([table], [], refused=refused) == []
    assert refused == [votes.TABLE_TOTALS]
    # ... and read as before where they agree
    refused = []
    found = votes.parse_tables([table[:-1] + [["3", "2", "1"]]], [], refused=refused)
    assert names(found) == {"for": ["Barnes", "Crawshaw", "Looker (Lord Mayor)"], "against": ["Aspden", "Ayre"],
                            "abstain": ["Carr"]}
    assert refused == []


def test_a_row_of_totals_with_the_word_total_is_no_councillor_ipswich():
    # E07000202:2035:13287:0, as its page showed it: "Total" was read as a councillor voting for, 31 for where the
    # minutes give 30. Ipswich's site refuses the development machine, so the row is set out both ways it can be
    for last in (["Total\n3", "1", "1"], ["Total 3", "1", "1"]):
        table = [["For the Budget", "Against the Budget", "Abstention"], ["Leeder", "Hall", "Lockington"],
                 ["Ross", "", ""], ["Studd", "", ""], last]
        found = votes.parse_tables([table], [])
        assert names(found) == {"for": ["Leeder", "Ross", "Studd"], "against": ["Hall"], "abstain": ["Lockington"]}
        refused: list[str] = []
        assert votes.parse_tables([table[:-2] + [last]], [], refused=refused) == []
        assert refused == [votes.TABLE_TOTALS]


def test_a_table_of_marks_whose_totals_disagree_is_counted():
    # the mark table's own check (Barnet, decision 68) now counts the vote it leaves out
    table = [["Name", "For", "Against", "Abstain"], ["Cllr J Carr", "X", "", ""], ["Cllr S Smith", "", "X", ""],
             ["Total", "2", "1", "0"]]
    refused: list[str] = []
    assert votes.parse_tables([table], [], refused=refused) == []
    assert refused == [votes.TABLE_TOTALS]


def test_a_table_left_out_keeps_the_numbers_of_the_votes_after_it():
    wrong = [["For", "Against", "Abstained"], ["Cllr Barnes", "Cllr Aspden", ""], ["2", "1", "0"]]
    right = [["For", "Against", "Abstained"], ["Cllr Barnes", "Cllr Aspden", ""], ["1", "1", "0"]]
    found = votes.parse_tables([wrong, right], [])
    assert {v.block for v in found} == {1}


# 3. A side's names in two columns

def test_a_heading_over_two_columns_is_in_both_coventry():
    # E08000026:13534:46061:0, as its page showed it: "For" over both columns of the names for, which was read a
    # column out: the second column of those for as against, and those against as abstaining
    html = ('<table><tr><td colspan="2">For</td><td>Against</td><td>Abstain</td></tr>'
            "<tr><td>A Khan</td><td>J Lepoidevin</td><td>A Bryant</td><td></td></tr>"
            "<tr><td>N Akhtar</td><td>A Tucker</td><td>A Cole</td><td></td></tr>"
            "<tr><td>R Lancaster</td><td></td><td></td><td></td></tr></table>")
    assert tables(html)[0][0] == ["For", "For", "Against", "Abstain"]
    found = votes.parse_tables(vote_tables(html), [])
    assert names(found) == {"for": ["A Khan", "J Lepoidevin", "N Akhtar", "A Tucker", "R Lancaster"],
                            "against": ["A Bryant", "A Cole"]}
    assert found[0].excerpt.startswith("For | Against | Abstain …")
    # stored as it was read before, the heading one cell short of its rows: left out and counted, not read a column out
    stored = [["For", "Against", "Abstain"], ["A Khan", "J Lepoidevin", "A Bryant", ""],
              ["N Akhtar", "A Tucker", "A Cole", ""]]
    refused: list[str] = []
    assert votes.parse_tables([stored], [], refused=refused) == []
    assert refused == [votes.TABLE_COLUMNS]
    # ... and any other cell over two columns is followed by an empty one
    assert tables('<table><tr><td colspan="2">Name</td><td>For</td></tr></table>')[0][0] == ["Name", "", "For"]


def test_a_column_with_no_heading_after_a_side_is_its_names_only_where_the_totals_say_so_coventry():
    # E08000026:12520:34365:0 and others, as their pages showed them ("For |  | Against | Abstain"): the names for ran
    # on into the column with no heading, which was not read, so the side stopped part of the way through the
    # alphabet (Akhtar to Lancaster). Read where the table's own totals count them with the side before; else left
    # out, and counted
    rows = [["For", "", "Against", "Abstain"], ["N Akhtar", "J Lepoidevin", "A Bryant", ""],
            ["R Lancaster", "A Tucker", "", ""]]
    refused: list[str] = []
    assert votes.parse_tables([rows], [], refused=refused) == []
    assert refused == [votes.TABLE_BLANK_COLUMN]
    for last in (["4", "", "1", "0"], ["2", "2", "1", "0"]):        # the side's total, or one under each column
        found = votes.parse_tables([rows + [last]], [])
        assert names(found) == {"for": ["N Akhtar", "J Lepoidevin", "R Lancaster", "A Tucker"],
                                "against": ["A Bryant"]}
    refused = []
    assert votes.parse_tables([rows + [["2", "", "1", "0"]]], [], refused=refused) == []
    assert refused == [votes.TABLE_BLANK_COLUMN]
    # an empty column with no heading changes nothing
    empty = [["For", "Against", "Abstain", "", ""], ["N Akhtar", "A Bryant", "", "", ""]]
    assert names(votes.parse_tables([empty], [])) == {"for": ["N Akhtar"], "against": ["A Bryant"]}


def test_rows_shorter_than_the_heading_with_names_read_nowhere_else_broxtowe():
    # E07000172:298:3084:1: cells over two columns, stored before they were set out over both, left rows of two
    # cells under a heading of three; those rows were passed over as a table inside a cell, and the vote shown as 1, 1
    # and 1. Shortened
    stored = [["For", "Against", "Abstention"], ["D Bagshaw", "E H Atherton", "M Brown"],
              ["S A Bagshaw", "L A Ball BEM"], ["G Marshall", "D D\nPringle"], ["H E Skinner"]]
    refused: list[str] = []
    assert votes.parse_tables([stored], [], refused=refused) == []
    assert refused == [votes.TABLE_COLUMNS]
    html = ('<table><tr><td>For</td><td>Against</td><td>Abstention</td></tr>'
            '<tr><td>D Bagshaw</td><td>E H Atherton</td><td>M Brown</td></tr>'
            '<tr><td>S A Bagshaw</td><td colspan="2">L A Ball BEM</td></tr>'
            '<tr><td>G Marshall</td><td colspan="2">D D\nPringle</td></tr>'
            '<tr><td colspan="3">H E Skinner</td></tr></table>')
    found = votes.parse_tables(vote_tables(html), [])
    assert names(found) == {"for": ["D Bagshaw", "S A Bagshaw", "G Marshall", "H E Skinner"],
                            "against": ["E H Atherton", "L A Ball BEM", "D D Pringle"], "abstain": ["M Brown"]}


# 4. A note in square brackets after a list

PEMBROKESHIRE = (
    "A recorded vote was requisitioned and the votes were noted as follows:\nFor the Motion\nCouncillors Jamie Adams, "
    "Steve\nAlderman and Phil Baker [3]\nAgainst the Motion\nCouncillors Rod Bowen, Aaron\nCarey, Jacob Williams and "
    "Michael Williams [4]\n[Councillors Di Clements and\nSam Kurtz were not present having already left the\nmeeting.]\n"
    "The Motion was\ncarried.\n")


def test_a_note_in_square_brackets_after_the_list_is_no_name_pembrokeshire():
    # W06000009:4789:38863:0: "... Jacob Williams and Michael Williams [22] [Councillors Di Clements and Sam Kurtz
    # were not present ...]": the note took the last name with it, 21 read where the minutes print [22]. Shortened
    m = members("Jamie Adams", "Steve Alderman", "Phil Baker", "Rod Bowen", "Aaron Carey", "Jacob Williams",
                "Michael Williams", "Di Clements", "Sam Kurtz")
    refused: list[str] = []
    found = votes.parse(PEMBROKESHIRE, m, refused=refused)
    assert sides(found) == {"for": ["Jamie Adams", "Steve Alderman", "Phil Baker"],
                            "against": ["Rod Bowen", "Aaron Carey", "Jacob Williams", "Michael Williams"]}
    assert votes.refusal(found) is None and refused == []


def test_a_count_in_square_brackets_before_a_note_is_checked():
    # "[4]" before "[Councillors ...": the count is the list's, and is checked against the names read
    m = members("Jamie Adams", "Steve Alderman", "Phil Baker", "Rod Bowen", "Aaron Carey", "Jacob Williams",
                "Michael Williams")
    found = votes.parse(PEMBROKESHIRE.replace("[4]", "[5]"), m)
    assert "(5)" in (votes.refusal(found) or "")
    # ... and so is Dundee's "(5);" in a vote's stored extract, which up to now the guard passed over (the text's own
    # reading checks it as it reads)
    text = ("On a division, there voted for the motion - Councillors Anderson, Black and Tolland (3); and for the "
            "amendment - Councillors Coleman and Crichton (2) - whereupon the motion was declared carried.")
    found = votes.parse(text, members("Anderson", "Black", "Tolland", "Coleman", "Crichton"))
    assert votes.refusal(found) is None
    wrong = [replace(v, excerpt=v.excerpt.replace("(3)", "(4)")) for v in found]
    assert "(4)" in (votes.refusal(wrong) or "")


def test_a_paragraph_number_after_a_list_whose_heading_gives_its_count_is_no_count_kent():
    # E10000016:8193:minutes:5, as stored: "Abstain (4) Mr J Burden, ... Dr L Sullivan (33) RESOLVED that": the "(33)"
    # is the next paragraph's number. The heading gives the list's count, so a number after the list is not checked
    text = ("the voting was as follows: For (2) Mr R Bird, Mr I Chittenden Against (1) Mr D Daley Abstain (2) "
            "Mr J Burden, Dr L Sullivan (33) RESOLVED that Substantive Motion carried")
    found = votes.parse(text, members("R Bird", "I Chittenden", "D Daley", "J Burden", "L Sullivan"))
    assert {s: len(n) for s, n in sides(found).items()} == {"for": 2, "against": 1, "abstain": 2}
    stored = [replace(v, excerpt=text) for v in found]
    assert votes.refusal(stored) is None
    # with no count in its heading, a count after the list is still the list's
    assert "(3)" in (votes.refusal([replace(v, excerpt=text.replace("Abstain (2)", "Abstain:").replace("(33)", "(3);"))
                                    for v in found]) or "")


# 5. Each member's vote as a word, under its side's heading

KINGS_LYNN = [["Name", "For", "Against", "Abstain"], ["Anota", "For", "", ""], ["Ayres", "For", "", ""],
              ["Beal", "For", "", ""], ["Coates", "", "Against", ""], ["Collop", "For", "", ""],
              ["Dickinson", "", "Against", ""], ["Fry", "", "Against", ""], ["de Whalley", "For", "", ""],
              ["TOTAL", "5", "3", ""]]


def test_a_vote_as_a_word_under_its_sides_heading_kings_lynn():
    # E07000146:6725:44407:0: the name was taken from the cell before the word, so a word "Against" took the empty
    # "For" cell for its name and was passed over; the heading row was read as members ("Name" for, "For" against),
    # and the TOTAL row not checked: 36 for and 1 against shown, where the minutes give 35 and 12. Shortened
    refused: list[str] = []
    found = votes.parse_tables([KINGS_LYNN], [], refused=refused)
    assert names(found) == {"for": ["Anota", "Ayres", "Beal", "Collop", "de Whalley"],
                            "against": ["Coates", "Dickinson", "Fry"]}
    assert refused == []
    # a TOTAL row that disagrees leaves the table out, and counts it
    wrong = KINGS_LYNN[:-1] + [["TOTAL", "6", "3", ""]]
    assert votes.parse_tables([wrong], [], refused=refused) == []
    assert refused == [votes.TABLE_TOTALS]
    # a word under another side's heading: the table is not read
    refused = []
    moved = KINGS_LYNN[:3] + [["Beal", "Against", "", ""]] + KINGS_LYNN[4:-1]
    assert votes.parse_tables([moved], [], refused=refused) == []
    assert refused == [votes.TABLE_WORD_COLUMN]


def test_a_heading_councillor_over_the_names_is_no_member_kings_lynn():
    # E07000146:6841:44819:0: "Councillor | For | Against | Abstain" was read as a member with no name, 37 for where
    # the minutes give 36. Shortened
    rows = [["Councillor", "For", "Against", "Abstain"], ["Ayres", "For", "", ""], ["Beales", "For", "", ""],
            ["Bhondi", "For", "", ""], ["Bland", "For", "", ""], ["Blunt", "For", "", ""], ["TOTAL", "5", "0", "0"]]
    found = votes.parse_tables([rows], [])
    assert names(found) == {"for": ["Ayres", "Beales", "Bhondi", "Bland", "Blunt"]}


def test_two_members_to_a_row_with_a_row_that_looks_like_a_heading_is_read_as_before_oldham():
    # "Al-Hamdani Sam | FOR | Ibrahim Nyla | AGAINST" has a "For" and an "Against" cell, but is a row of members
    rows = [["Al-Hamdani Sam", "FOR", "Ibrahim Nyla", "AGAINST"], ["Akhtar Shoab", "FOR", "Hussain Sajed", "AGAINST"],
            ["Ali Mohon", "AGAINST", "", ""]]
    assert names(votes.parse_tables([rows], [])) == {"for": ["Al-Hamdani Sam", "Akhtar Shoab"],
                                                      "against": ["Ali Mohon", "Ibrahim Nyla", "Hussain Sajed"]}
