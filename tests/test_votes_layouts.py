"""Named votes in three layouts the parser misread, found among councils with votes found and all left out (15 December
2026): a roll call written one member to a line with their vote after a dash (Chichester), a table whose column of
names and column of votes a PDF's text gives one after the other (Rossendale), and a Scottish division whose options
are named with their counts, "Motion – 17 votes being:-" (Dumfries and Galloway). Each text is in the council's own
layout, shortened, with made-up members. None of them may put a councillor on a side the minutes don't (K2): a vote
that can't be read with confidence is left out, and counted."""

from councils.parse import votes
from councils.parse.votes import Member


def members(*names: str) -> list[Member]:
    return [Member(n, f"Councillor {n}", "Committee Member") for n in names]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.name)
    return out


# 1. A roll call, one member to a line (Chichester)

ROLL = ("Cllr Ward asked Cllr Archer to confirm his request for a recorded vote.\n"
        "The following recorded vote took place:\n"
        "Cllr Archer – Abstain\nCllr Baker – For\nCllr Cotter – Against\nCllr Dunmore – For\nCllr Elmhurst – Absent\n"
        "Cllr Fairley – For\nCllr Garrow - Against\n"
        "For = 3\nAgainst = 2\nAbstain = 1\nAbsent = 1\n"
        "In a vote using a show of hands recommendations B, C\nand D were also carried.")
MEMBERS = members("Archer", "Baker", "Cotter", "Dunmore", "Elmhurst", "Fairley", "Garrow")


def test_a_roll_call_one_member_to_a_line_chichester():
    # E07000225:1818:15247: each line's "– For" was read as a side's heading, so each vote was left out as "names
    # read for no side but against"; the absent member casts no vote
    refused: list[str] = []
    found = votes.parse(ROLL, MEMBERS, refused=refused)
    assert sides(found) == {"abstain": ["Archer"], "for": ["Baker", "Dunmore", "Fairley"],
                            "against": ["Cotter", "Garrow"]}
    assert refused == [] and all(v.member_id for v in found) and {v.block for v in found} == {0}
    assert found[0].excerpt == "Name | Vote … (6 members)" and votes.is_table_excerpt(found[0].excerpt)
    assert found[0].outcome == "carried"


def test_a_roll_call_whose_totals_disagree_is_left_out():
    # the totals must be the votes listed, the absent members' too where given
    for wrong in ("For = 4\nAgainst = 2", "For = 3\nAgainst = 2\nAbstain = 1\nAbsent = 2"):
        refused: list[str] = []
        text = ROLL.replace("For = 3\nAgainst = 2\nAbstain = 1\nAbsent = 1", wrong)
        assert votes.parse(text, MEMBERS, refused=refused) == []
        assert refused == [votes.ROLL_TOTALS]


def test_a_roll_call_with_a_side_whose_count_is_not_printed_is_left_out():
    refused: list[str] = []
    assert votes.parse(ROLL.replace("Abstain = 1\n", ""), MEMBERS, refused=refused) == []
    assert refused == [votes.ROLL_TOTALS]


def test_a_roll_call_with_no_totals_after_it_is_left_out():
    # a page's heading inside the list could end it early, and only the totals show that every member was read
    refused: list[str] = []
    text = ROLL.replace("For = 3\nAgainst = 2\nAbstain = 1\nAbsent = 1\n", "")
    assert votes.parse(text, MEMBERS, refused=refused) == []
    assert refused == [votes.ROLL_NO_TOTALS]


def test_a_roll_call_wrapped_over_lines_and_its_totals_in_words_chichester():
    # E07000225:1196:8582 and 1692:12972: a narrow column wraps a line before or after its dash, or after a title or
    # a first name; the totals are a sentence, or "For =" above its count
    text = ("Cllr Archer requested a\nrecorded vote. The vote was as\nfollows:\n"
            "Cllr Archer –\nAgainst\nCllr Baker\n– For\nCllr\nCotter – Against\nCllr Dev\nDunmore – For\n"
            "Cllr Elmhurst – Absent from vote\nCllr Fairley – For\n"
            "The vote was not carried 2\nagainst, 3 for and 1 absent.\nRESOLVED\nThat the motion be referred.")
    found = votes.parse(text, MEMBERS, refused=(refused := []))
    assert sides(found) == {"against": ["Archer", "Cotter"], "for": ["Baker", "Dev Dunmore", "Fairley"]}
    assert refused == [] and found[0].outcome == "lost"
    text = text.replace("The vote was not carried 2\nagainst, 3 for and 1 absent.",
                        "Totals:\nFor =\n3\nAgainst =\n2\nAbstain =\n0\nAbsent =\n1")
    assert len(votes.parse(text, MEMBERS)) == 5


def test_a_roll_call_whose_totals_give_the_two_sides_as_votes_to_votes():
    # "The vote was carried by 30 votes to 4 with two absent members.": the pair, in either order, must be the two
    # sides' counts
    text = ROLL.replace("Cllr Archer – Abstain", "Cllr Archer – For").replace(
        "For = 3\nAgainst = 2\nAbstain = 1\nAbsent = 1", "The\nvote was carried by 4 votes to 2 with one absent\nmember.")
    assert {s: len(n) for s, n in sides(votes.parse(text, MEMBERS)).items()} == {"for": 4, "against": 2}
    refused: list[str] = []
    assert votes.parse(text.replace("4 votes to 2", "4 votes to 3"), MEMBERS, refused=refused) == []
    assert refused == [votes.ROLL_TOTALS]


def test_fewer_than_five_lines_or_a_list_of_absences_is_no_roll_call():
    text = "Cllr Archer – Apologies\nCllr Baker – Apologies\nCllr Cotter – Absent\nCllr Dunmore – Apologies\n" \
           "Cllr Elmhurst – Apologies\nCllr Fairley – For\n"
    refused: list[str] = []
    assert votes.parse(text, MEMBERS, refused=refused) == [] and votes.ROLL_NO_TOTALS not in refused


# 2. A table's two columns, one after the other (Rossendale)

def columns(names: list[str], words: list[str], totals: str = "For: \nAgainst: \nAbstentions: \n\n3 \n2 \n0 \n") -> str:
    return ("Councillors Fairley, Garrow and Archer requested a named vote. \n\nMembers voted as follows: \n\nName  \n"
            + "".join(f"Cllr {n} \n" for n in names) + "\nVote  \n" + "".join(f"{w} \n" for w in words)
            + "\n" + totals + "\nResolved: \nThat Council agrees the recommendations.")


NAMES = ["Archer", "Baker", "Cotter", "Dunmore", "Fairley"]
WORDS = ["For", "Against", "For", "For", "Against"]


def test_a_tables_column_of_names_then_its_column_of_votes_rossendale():
    # E07000125:1-20260304:minutes: "Name", a line for each member, then "Vote" and a line for each vote, and the
    # table's totals beside them: the votes were read as sides' headings with no names, and the vote left out
    refused: list[str] = []
    found = votes.parse(columns(NAMES, WORDS), MEMBERS, refused=refused)
    assert sides(found) == {"for": ["Archer", "Cotter", "Dunmore"], "against": ["Baker", "Fairley"]}
    assert refused == [] and all(v.member_id for v in found) and votes.is_table_excerpt(found[0].excerpt)
    # the votes first, their totals after them, then the names and the labels (E07000125:1-20220316:minutes)
    text = ("Voting took place as follows: \n\nVote  \n" + "".join(f"{w} \n" for w in WORDS) + "3 \n2 \n0 \n\nName  \n"
            + "".join(f"Cllr {n} \n" for n in NAMES) + "For: \nAgainst: \nAbstentions: \n\nResolved: \nAgreed.")
    assert sides(votes.parse(text, MEMBERS)) == sides(found)


def test_a_table_over_two_pages_pairs_each_pages_columns_rossendale():
    # E07000125:1-20250305:minutes: 13 names and their 13 votes on one page, 12 and 12 on the next
    text = ("Name  \nCllr Archer \nCllr Baker \nCllr Cotter \nVote  \nFor \nAgainst \nFor \n\n"
            "Cllr Dunmore \nCllr Fairley \nFor: \nAgainst: \nAbstentions: \nFor \nAgainst \n3 \n2 \n0 \n")
    assert sides(votes.parse(text, MEMBERS)) == {"for": ["Archer", "Cotter", "Dunmore"], "against": ["Baker", "Fairley"]}


def test_a_tables_columns_that_dont_pair_up_or_add_up_are_left_out():
    # a vote lost from its column (E07000125:1-20251217:minutes, two members' votes printed after "Resolved:"), the
    # totals disagreeing with the votes, or no totals at all: which vote is whose can't be told for certain
    for text in (columns(NAMES, WORDS[:4]), columns(NAMES, WORDS, "For: \nAgainst: \nAbstentions: \n\n4 \n1 \n0 \n"),
                 columns(NAMES, WORDS, "")):
        refused: list[str] = []
        assert votes.parse(text, MEMBERS, refused=refused) == []
        assert refused == [votes.COLUMNS_APART]


# 3. A Scottish division's options with their counts (Dumfries and Galloway)

DIVISION = ("3.3 On a vote undertaken by\nroll call, Members voted as follows:\n"
            "Motion – 3 votes being:\nAnn Archer, Ben Baker and Cara\nCotter.\n"
            "Amendment – 2 votes being:\nDev Dunmore and Finn Fairley.\n"
            "Abstentions – 1 being:\nGus Garrow.\nDecision\nAGREED to appoint the slate.")
FULL = [Member(n, f"Councillor {n}", "Committee Member") for n in
        ("Ann Archer", "Ben Baker", "Cara Cotter", "Dev Dunmore", "Finn Fairley", "Gus Garrow")]


def test_a_divisions_options_named_with_their_counts_dumfries_and_galloway():
    # S12000006:6441:16709: "Motion – 17 votes being:-" and "Amendment – 10 votes being:-" were no side's heading,
    # so only the abstentions were read, and the vote left out
    refused: list[str] = []
    found = votes.parse(DIVISION, FULL, refused=refused)
    assert sides(found) == {"for": ["Ann Archer", "Ben Baker", "Cara Cotter"],
                            "against": ["Dev Dunmore", "Finn Fairley"], "abstain": ["Gus Garrow"]}
    assert refused == [] and {v.question for v in found} == {votes.MOTION_OR_AMENDMENT}
    # "Abstention – 1 being Gus Garrow.", with no colon; "Amendment :- 2 votes being:-"; "Motion – 3 being:-"
    text = DIVISION.replace("Abstentions – 1 being:\n", "Abstention – 1 being ").replace(
        "Amendment – 2 votes being:", "Amendment :- 2 votes being:-").replace("Motion – 3 votes", "Motion – 3")
    assert sides(votes.parse(text, FULL)) == sides(found)


def test_a_count_that_disagrees_with_the_names_leaves_the_division_out():
    refused: list[str] = []
    assert votes.parse(DIVISION.replace("Motion – 3", "Motion – 4"), FULL, refused=refused) == []
    assert refused == ["for: 4 printed, 3 names read"]


def test_the_list_ends_at_a_decision_numbered_as_a_paragraph():
    # S12000006:6458:16965: "... and John Young. Decision 3.4 AGREED to remove ..." ran on into the list
    text = DIVISION.replace("Decision\nAGREED", "Decision\n3.4 AGREED")
    assert sides(votes.parse(text, FULL))["abstain"] == ["Gus Garrow"]


def test_one_option_read_without_the_other_is_left_out():
    # S12000006:5246:7244: "Amendment being 22 votes being:-" is no heading; the motion's side alone, announced as a
    # roll call, was shown as the whole vote
    refused: list[str] = []
    text = DIVISION.replace("Amendment – 2 votes being:", "Amendment being 2 votes being:")
    assert votes.parse(text, FULL, refused=refused) == []
    assert votes.DIVISION_ONE_OPTION in refused


def test_a_division_between_two_amendments_after_one_left_out_keeps_its_sides_dumfries_and_galloway():
    # S12000006:6523:17795: a division between two amendments is left out, and the next, between the counter
    # amendment and the motion, began after its abstentions: its counter amendment was taken as the first
    # division's, and the motion's side shown alone
    text = ("6.5 On a vote taken by roll call between the Counter Counter Amendment and the Counter Amendment "
            "Members voted as follows:-\n6.6 Counter\nCounter Amendment – 1 votes being:-\nGus Garrow.\n"
            "6.7 Counter\nAmendment – 2 votes being:-\nDev Dunmore and Finn Fairley.\n"
            "6.8\nAbstentions – 3 votes being:-\nAnn Archer, Ben Baker and Cara Cotter.\n"
            "PROCEDURE – The Counter amendment moved forward.\n"
            "6.13 On a vote taken by roll call between the Counter Amendment and the Motion Members voted as follows:-\n"
            "6.14 Counter\nAmendment – 3 votes being:-\nDev Dunmore, Finn Fairley and Gus Garrow.\n"
            "6.15 Motion\n– 2 votes being:-\nAnn Archer and Ben Baker.\n"
            "6.16\nAbstentions – 1 being:-\nCara Cotter.\nDecision\nAGREED")
    refused: list[str] = []
    found = votes.parse(text, FULL, refused=refused)
    assert sides(found) == {"against": ["Dev Dunmore", "Finn Fairley", "Gus Garrow"],
                            "for": ["Ann Archer", "Ben Baker"], "abstain": ["Cara Cotter"]}
    assert refused == ["a division between 2 options"]
