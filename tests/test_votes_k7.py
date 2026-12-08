"""The council parser's remaining items from the audit of December 2026 (the research plan of 8 December 2026, K7;
docs/DECISIONS.md, 73): casting votes (PAR-FC-04), role titles kept in names (PAR-FC-07), "carried" said of the motion
or the amendment (PAR-FC-10), page headers and footers in PDF minutes (PAR-FC-11) and Bristol's vote table
(PAR-FC-13). Each text is the minutes' own words, from the extract the site showed or the council's own document;
where a list is shortened, its printed counts are shortened with it. None of them may put a councillor on a side the
minutes don't."""

from councils.api import titles
from councils.parse import votes
from councils.parse.votes import Member


def members(*names: str, roles: dict[str, str] | None = None) -> list[Member]:
    return [Member(n, n, (roles or {}).get(n, "Committee Member")) for n in names]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id or v.name)
    return out


def shown(outcome: str, f: int, a: int, question: str = "") -> str:
    return titles.outcome({"outcome": outcome, "counts": {"for": f, "against": a, "abstain": 0}, "question": question})


# PAR-FC-04: casting votes

def test_a_tie_decided_by_the_casting_vote_says_so():
    # East Cambridgeshire, 24 February 2026 (E07000009:1-20260224:minutes:1)
    text = ("FOR (2) Cllrs Cane and Trapp AGAINST (2) Cllrs Bailey and Hunt Abstain (0) The vote was tied and in "
            "accordance with Council Procedure Rule 9.1.4, the Chair had a casting vote which she used to vote against "
            "the amendment detailed above, and so the amendment fell.")
    found = votes.parse(text, members("Cane", "Trapp", "Bailey", "Hunt"))
    assert sides(found) == {"for": ["Cane", "Trapp"], "against": ["Bailey", "Hunt"]}
    assert {v.outcome for v in found} == {"lost on the casting vote"}
    assert shown("lost on the casting vote", 2, 2) == "lost on the casting vote"


def test_a_casting_vote_for_the_motion_in_a_scottish_division():
    # Aberdeen (S12000033:7197:78809:0): the motion carried, by the Lord Provost's casting vote
    text = ("On a division, there voted:- For the motion (2) - Councillors Allan and Bell. For the amendment (2) - "
            "Councillors Cooke and Copland. There being an equality of votes, in terms of Standing Order 32.7 the Lord "
            "Provost exercised his casting vote in favour of the motion. The Council resolved:- to approve the motion.")
    found = votes.parse(text, members("Allan", "Bell", "Cooke", "Copland"))
    assert sides(found) == {"for": ["Allan", "Bell"], "against": ["Cooke", "Copland"]}
    assert {v.outcome for v in found} == {"motion carried on the casting vote"}
    assert shown("motion carried on the casting vote", 2, 2, votes.MOTION_OR_AMENDMENT) == \
        "motion carried on the casting vote"


def test_a_casting_vote_declined_or_without_a_tie_gives_no_result_of_its_own():
    # Plymouth (E06000015:10019:minutes:0): "The Mayor declined to use their casting vote. The motion was lost."
    text = ("For: Councillors Allen and Bannerman (2). Against: Councillors Carson and Dann (2). The Mayor declined to "
            "use their casting vote. The motion was lost.")
    found = votes.parse(text, members("Allen", "Bannerman", "Carson", "Dann"))
    assert {v.outcome for v in found} == {"lost"}
    # a casting vote only decides a tie: "lost on the casting vote" beside 18 for and 17 against is not shown
    assert shown("lost on the casting vote", 18, 17) == ""


def test_a_casting_vote_that_disagrees_with_the_result_given_shows_neither():
    text = ("For: Councillors Allen and Bannerman (2). Against: Councillors Carson and Dann (2). The Chair used her "
            "casting vote in favour. The recommendation was lost.")
    found = votes.parse(text, members("Allen", "Bannerman", "Carson", "Dann"))
    assert sides(found) == {"for": ["Allen", "Bannerman"], "against": ["Carson", "Dann"]}
    assert {v.outcome for v in found} == {""}


# PAR-FC-07: role titles kept in names

def test_role_titles_are_not_part_of_a_members_name():
    assert votes.plain_name("The Right Worshipful the Lord Mayor Councillor Gemma Rolstone") == "Gemma Rolstone"
    assert votes.plain_name("The Rt. Hon. the Lord Mayor, Councillor Kate Nicholl") == "Kate Nicholl"
    assert votes.plain_name("David Cameron, the Lord Provost") == "David Cameron"
    assert votes.plain_name("Steve Delaney, the Depute Provost") == "Steve Delaney"
    assert votes.plain_name("Provost Lorraine Cameron") == "Lorraine Cameron"
    assert votes.plain_name("Elected Mayor, Gordon Oliver") == "Gordon Oliver"
    assert votes.plain_name("Chris Cooke - Elected Mayor") == "Chris Cooke"
    assert votes.plain_name("Barry Rawlings - Leader of the Council and Cabinet Member for Strategic Partnerships, "
                            "Economy, and Effective Council") == "Barry Rawlings"
    assert votes.plain_name("Lord Sahota, Councillor") == "Lord Sahota"
    assert votes.plain_name("The Deputy Mayor, Councillor Dominique Williams") == "Dominique Williams"
    # a peer's title is their name; a surname is a surname; a role alone stays as written
    for name in ("Lord Bailey", "The Lord Fuller OBE", "Jim Lord", "Maia Salman-Lord", "Lord Mayor", "Kate Smith-Jones"):
        assert votes.plain_name(name) == name


def test_a_role_alone_is_whoever_held_it_at_the_meeting_and_no_one_by_their_name():
    # Aberdeen, 14 December 2020 (S12000033:7197:78817:0): "Lord Provost" and "Depute Provost" were both matched to
    # the member whose name in the council's lists ended "the Depute Provost", so one member was on a side twice
    ms = members("Barney Crockett", "Jennifer Stewart, the Depute Provost", "Hazel Cameron")
    m = votes.Matcher(ms)
    assert m.match("Lord Provost") == ""                       # no one is recorded in that role at this meeting
    assert m.match("Depute Provost") == ""
    assert m.match("Stewart") == "Jennifer Stewart, the Depute Provost"    # found by her name, not her title
    held = votes.Matcher(members("Barney Crockett", "Jennifer Stewart", roles={"Barney Crockett": "Lord Provost",
                                                                              "Jennifer Stewart": "Depute Provost"}))
    assert held.match("Lord Provost") == "Barney Crockett"
    assert held.match("Depute Provost") == "Jennifer Stewart"
    assert held.match("the Lord Provost") == "Barney Crockett"


def test_a_name_with_a_role_after_it_is_found_by_the_name():
    # Leicester: "Soulsby (City Mayor)"; Cambridgeshire: "Jay Mercer - Leader" in the council's own lists
    m = votes.Matcher(members("Sir Peter Soulsby", "Jay Mercer - Leader"))
    assert m.match("Soulsby (City Mayor)") == "Sir Peter Soulsby"
    assert m.match("Mercer") == "Jay Mercer - Leader"


# PAR-FC-10: "carried" said of the motion or the amendment

def test_a_scottish_division_says_which_was_carried():
    # Falkirk (S12000014:3107:16852:0): 13 for the motion, 16 for the amendment, shown as "carried"
    text = ("For the motion (2) – Councillors Alexander and Balfour. For the amendment (3) – Provost Buchanan; and "
            "Councillors Aitchison and Bissett. Decision Council agreed the amendment.")
    found = votes.parse(text, members("Alexander", "Balfour", "Aitchison", "Bissett", "Buchanan",
                                      roles={"Buchanan": "Provost"}))
    assert sides(found) == {"for": ["Alexander", "Balfour"], "against": ["Buchanan", "Aitchison", "Bissett"]}
    assert {v.question for v in found} == {votes.MOTION_OR_AMENDMENT}
    assert {v.outcome for v in found} == {"amendment carried"}
    # "carried" alone doesn't say which of the two (the live site's older reading): not shown
    assert shown("carried", 13, 16, votes.MOTION_OR_AMENDMENT) == ""
    assert shown("amendment carried", 13, 16, votes.MOTION_OR_AMENDMENT) == "amendment carried"
    assert shown("motion carried", 13, 16, votes.MOTION_OR_AMENDMENT) == ""
    assert titles.description({"outcome": "amendment carried", "counts": {"for": 13, "against": 16, "abstain": 0},
                               "question": votes.MOTION_OR_AMENDMENT, "kind": "council", "date": "2019-06-27",
                               "item": "Capital Programme"}, "Falkirk Council").startswith(
        "Amendment carried, 13 for the motion, 16 for the amendment")


def test_the_motion_was_lost_means_the_amendment_was_carried_and_one_of_several_amendments_says_nothing():
    text = ("For the motion (2) – Councillors Alexander and Balfour. For the amendment (1) – Councillor Bissett. "
            "The motion was carried.")
    found = votes.parse(text, members("Alexander", "Balfour", "Bissett"))
    assert {v.outcome for v in found} == {"motion carried"}
    text = ("There being no overall majority, Amendment 2 fell and a further vote was taken between the motion and "
            "Amendment 1. For the motion (2) – Councillors Alexander and Balfour. For the amendment (1) – Councillor "
            "Bissett. Decision Council noted the report.")
    found = votes.parse(text, members("Alexander", "Balfour", "Bissett"))
    assert {v.outcome for v in found} == {""}


def test_the_substantive_motions_result_after_a_vote_on_an_amendment_is_not_the_amendments():
    text = ("For the amendment: Councillors Allen and Bannerman. Against the amendment: Councillors Carson, Dann and "
            "Evans. The substantive motion was carried.")
    found = votes.parse(text, members("Allen", "Bannerman", "Carson", "Dann", "Evans"))
    assert sides(found) == {"for": ["Allen", "Bannerman"], "against": ["Carson", "Dann", "Evans"]}
    assert {v.outcome for v in found} == {""}


# PAR-FC-11: page headers and footers in PDF minutes

def test_a_page_footer_inside_a_list_of_names_east_cambridgeshire():
    # East Cambridgeshire, 20 February 2024, as its PDF's text reads: refused before, the footer having been read
    # into the last name of the For list ("Wilson Page 21 200224 Council Mins")
    text = ("Following a request for a recorded vote, the Amendment was lost with 9 \nvotes in favour, 14 votes against "
            "and 0 abstentions: \n\nFOR:  (9)  Cllrs  Akinwale,  Cane,  Colbert,  Dupré,  Holtzmann, \nInskip, Trapp, "
            "Wade and Wilson \n\nPage 21 \n\n200224 Council Mins \n\n \n \n \n \n \n\nAGAINST: (14) Cllrs "
            "Ambrose-Smith, Bailey, Brown, Bovingdon, \nEdwards,  Goldsack,  Goodearl,  Huffer,  Hunt,  Lay,  Miller,  "
            "Pettitt, \nSharp and Vellacott. \n\nABSTENTIONS: (0) \n\nReturning to the substantive motion, ...")
    names = ["Akinwale", "Cane", "Colbert", "Dupré", "Holtzmann", "Inskip", "Trapp", "Wade", "Wilson", "Ambrose-Smith",
             "Bailey", "Brown", "Bovingdon", "Edwards", "Goldsack", "Goodearl", "Huffer", "Hunt", "Lay", "Miller",
             "Pettitt", "Sharp", "Vellacott"]
    found = votes.parse(text, members(*names))
    assert sides(found) == {"for": names[:9], "against": names[9:]}
    assert votes.refusal(found) is None
    assert "Page 21" not in found[0].excerpt and "Council Mins" not in found[0].excerpt


def test_page_marks_go_and_nothing_else_does():
    assert votes.without_page_marks("Cllrs Webber \n\nAgenda Item 7 - page 15 \n\n210223 Council Mins \n\nABSTENTIONS: "
                                    "(0)").split() == ["Cllrs", "Webber", "ABSTENTIONS:", "(0)"]
    assert votes.without_page_marks("The City of Edinburgh Council – 19 September 2019 Page 4 of 46\n(For the motion: "
                                    "The Lord Provost").strip() == "(For the motion: The Lord Provost"
    # words that may be names keep their place; only the page's number goes
    assert votes.without_page_marks("Rhead, Skinner, Tracey, Wright. Page 59\nAgainst: Boad") == \
        "Rhead, Skinner, Tracey, Wright.\nAgainst: Boad"
    # a heading next to a page's number is never taken for the page's own printing
    assert votes.without_page_marks("ABSTENTIONS: (0)\n\nPage 16\n\n200224 Council Mins\n\nIt was resolved").split() \
        == ["ABSTENTIONS:", "(0)", "It", "was", "resolved"]
    text = "as set out on page 4 of the Council Summons\nFor: 12"
    assert votes.without_page_marks(text) == text


# PAR-FC-13: Bristol's vote table

def test_bristols_table_of_surnames_and_whole_names():
    # Bristol, 12 February 2026 (E06000023:11904:44069:0): "| Surname | Councillor | For | Against | Abstain", read
    # as "Townsend Ani Townsend", which matched no one; its own misspellings ("Malik | Abdul Mali") go by the surname
    table = [["", "Surname", "Councillor", "For", "Against", "Abstain"],
             ["1", "Johnson", "Carole Johnson", "X", "", ""],
             ["2", "Townsend", "Ani Townsend", "", "X", ""],
             ["3", "Townsend", "Christine Townsend", "", "X", ""],
             ["4", "Malik", "Abdul Mali", "", "", "X"],
             ["5", "Martin", "Louis Marin", "", "X", ""],
             ["", "Total", "", "1", "3", "1"]]
    ms = members("Carole Johnson", "Ani Townsend", "Christine Townsend", "Abdul Malik", "Louis Martin")
    found = votes.parse_tables([table], ms)
    assert [(v.side, v.name, v.member_id) for v in found] == [
        ("for", "Carole Johnson", "Carole Johnson"), ("against", "Ani Townsend", "Ani Townsend"),
        ("against", "Christine Townsend", "Christine Townsend"), ("abstain", "Abdul Malik", "Abdul Malik"),
        ("against", "Louis Martin", "Louis Martin")]
