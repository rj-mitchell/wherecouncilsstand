"""Named votes and declarations of interest read from minutes text shaped like real councils' minutes."""

import re

from councils.parse import declarations, votes
from councils.parse.votes import Member

MEMBERS = [
    Member("1", "Councillor Peter Birkinshaw", "Committee Member"),
    Member("2", "Councillor Doug Birkinshaw", "Committee Member"),
    Member("3", "Councillor Jo Carr", "Committee Member"),
    Member("4", "Councillor Sam Smith", "Committee Member"),
    Member("5", "Councillor Alan Markham", "Mayor"),
    Member("6", "Councillor Kate Andrews BEM", "Committee Member"),
    Member("7", "Councillor Lee Lowe-Flello", "Committee Member"),
    Member("8", "Councillor Ken Richardson  Msc", "Committee Member"),
]


def by_side(found):
    out = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id or v.name)
    return out


def test_recorded_vote_with_wrapped_lines():
    text = ("Upon being put to the Vote, the\nMotion was lost.\nIn accordance with Standing\nOrder No 18(b) at the "
            "request of Councillor P Birkinshaw, supported by\nmore than 10 other Members, a recorded vote was taken "
            "on this\nMotion.\nIn favour of the\nMotion:\nCouncillors\nP Birkinshaw, Carr and Smith.\n"
            "Against the Motion:\nThe Mayor (Councillor Markham),\nand Councillors Andrews BEM, D Birkinshaw, "
            "Lowe-Flello and Richardson.\nAbstentions: None.")
    found = votes.parse(text, MEMBERS)
    assert by_side(found) == {"for": ["1", "3", "4"], "against": ["5", "6", "2", "7", "8"]}
    assert {v.outcome for v in found} == {"lost"}
    assert {v.question for v in found} == {"motion"}


def test_budget_vote_present_at_the_time_of_voting():
    text = ("In accordance with the requirements of the Local Authorities (Standing Orders) (England) (Amendment) "
            "Regulations 2014, a recorded vote was then taken. Those in favour of the motion, present at the time of "
            "voting: The Mayor (Councillor Markham) and Councillors Andrews BEM and Carr. Those against the motion, "
            "present at the time of voting: Councillors Smith and P Birkinshaw. Abstentions: Councillor "
            "Richardson. The motion was carried.")
    found = votes.parse(text, MEMBERS)
    assert by_side(found) == {"for": ["5", "6", "3"], "against": ["4", "1"], "abstain": ["8"]}
    assert {v.outcome for v in found} == {"carried"}


def test_two_votes_in_one_item():
    text = ("For the amendment: Councillors Carr and Smith. Against the amendment: Councillors Andrews BEM. "
            "The amendment was lost. For the motion: Councillors Andrews BEM and Carr. Against the motion: "
            "Councillor Smith. The motion was carried.")
    found = votes.parse(text, MEMBERS)
    assert sorted({v.block for v in found}) == [0, 1]
    assert {(v.block, v.question, v.outcome) for v in found} == {(0, "amendment", "lost"), (1, "motion", "carried")}


def test_unknown_name_kept_unmatched():
    found = votes.parse("In favour: Councillors Carr and Nobody. Against: Councillor Smith.", MEMBERS)
    assert [(v.name, v.member_id) for v in found if v.side == "for"] == [("Carr", "3"), ("Nobody", "")]


def test_ambiguous_surname_without_initial_is_unmatched():
    found = votes.parse("In favour: Councillor Birkinshaw. Against: Councillor Smith.", MEMBERS)
    assert [v.member_id for v in found if v.side == "for"] == [""]


def test_no_named_vote():
    assert votes.parse("Upon being put to the vote the motion was carried by 30 votes to 12.", MEMBERS) == []


def test_numbers_are_not_names():
    assert votes.parse("The delay for 18 months: was 168 days.", MEMBERS) == []


def test_declarations():
    text = ("Councillors Carr and Smith both declared a non-pecuniary interest in minute number 159 due to their "
            "positions on the board of Berneslai Homes. Councillor Markham declared a disclosable pecuniary "
            "interest in item 6 as a landowner and left the meeting.")
    found = declarations.parse(text, MEMBERS)
    assert [(d.member_id, d.interest) for d in found] == [("3", "non-pecuniary"), ("4", "non-pecuniary"),
                                                          ("5", "disclosable pecuniary")]
    assert "Berneslai Homes" in found[0].excerpt


def test_dashed_declaration():
    found = declarations.parse("Councillor Andrews – Item 7 – personal interest as a member of the trust.", MEMBERS)
    assert [(d.member_id, d.interest) for d in found] == [("6", "personal")]


def test_no_declarations():
    assert declarations.parse("There were no declarations of interest.", MEMBERS) == []


def test_for_in_ordinary_prose_is_not_a_vote():
    text = ("The Cabinet Member for: Customer Services presented the strategy. Priorities for - Regulatory, "
            "Governance and Staffing were agreed.")
    assert votes.parse(text, MEMBERS) == []


def test_single_side_after_announcement():
    text = "A recorded vote was taken. In favour of the motion: Councillors Carr and Smith. The motion was carried."
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4"]}


def test_vote_table():
    from councils.parse.minutes import vote_tables

    html = ("<p>A recorded vote took place.</p><table><tr><td>Recommendation 2.4</td></tr>"
            "<tr><td>Name</td><td>For</td><td>Against</td><td>Abstain</td><td>Absent</td></tr>"
            "<tr><td>Cllr J Carr</td><td>?</td><td>&nbsp;</td><td></td><td></td></tr>"
            "<tr><td>Cllr S Smith</td><td></td><td>?</td><td></td><td></td></tr>"
            "<tr><td>Cllr K Andrews</td><td></td><td></td><td>X</td><td></td></tr>"
            "<tr><td>Cllr A Markham</td><td></td><td></td><td></td><td>?</td></tr></table>")
    found = votes.parse_tables(vote_tables(html), MEMBERS)
    assert by_side(found) == {"for": ["3"], "against": ["4"], "abstain": ["6"]}


def test_count_table_is_not_a_named_vote():
    from councils.parse.minutes import vote_tables

    html = "<table><tr><td>For</td><td>Against</td><td>Abstain</td></tr><tr><td>30</td><td>12</td><td>1</td></tr></table>"
    assert votes.parse_tables(vote_tables(html), MEMBERS) == []


def test_namely_format():
    text = ("A recorded vote was taken on the formal Council Tax resolutions resulting as follows: For the resolutions "
            "3 votes (namely, the Mayor, Councillors Carr and Smith) Against the resolutions None Abstentions 1 vote "
            "(namely, Councillor Andrews)")
    found = votes.parse(text, MEMBERS)
    assert by_side(found) == {"for": ["5", "3", "4"], "abstain": ["6"]}


def test_names_before_side():
    text = ("it was declared CARRIED with 3 voting in favour and 1 against. (Councillors J Carr, S Smith and "
            "K Andrews voting in favour and Councillor Markham voting against).")
    found = votes.parse(text, MEMBERS)
    assert by_side(found) == {"for": ["3", "4", "6"], "against": ["5"]}
    assert {v.outcome for v in found} == {"carried"}


def test_heading_without_colon():
    text = ("Members Voting FOR the Resolutions below Councillors Jo Carr and Sam Smith. (2) Members Voting AGAINST the "
            "Resolutions below Councillors Kate Andrews. (1) The recommendations were therefore carried.")
    found = votes.parse(text, MEMBERS)
    assert by_side(found) == {"for": ["3", "4"], "against": ["6"]}
    assert {v.outcome for v in found} == {"carried"}


def test_count_after_last_name():
    found = votes.parse("For the Motion – Councillors Carr and Smith (2) Against the Motion – Councillor "
                        "Andrews (1)", MEMBERS)
    assert by_side(found) == {"for": ["3", "4"], "against": ["6"]}


def test_heading_ending_in_count_and_full_stop():
    text = ("FOR the Amendment (2): Carr and Smith. AGAINST the Amendment (0). ABSTAIN the Amendment (1): Andrews.")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4"], "abstain": ["6"]}


def test_names_after_none_are_not_guessed():
    text = ("A recorded vote was taken: FOR – Councillors: Carr Smith AGAINST – None ABSTENTIONS – None "
            "Councillors: Andrews Markham RESOLVED – that the tax base be noted.")
    assert votes.parse(text, MEMBERS) == []


def test_long_heading_before_colon():
    text = ("Members Voting FOR the proposal to add to the budget for the Town Hall Refurbishment: Councillors Jo Carr "
            "and Sam Smith (2) Members voting AGAINST the proposal: Councillors Kate Andrews (1)")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4"], "against": ["6"]}


def test_the_mayor_role():
    members = MEMBERS + [Member("9", "Councillor Pat Ray", "The Mayor")]
    members = [m for m in members if m.member_id != "5"]
    found = votes.parse("For: The Mayor; Councillors Carr. Against: Councillor Smith.", members)
    assert by_side(found)["for"] == ["9", "3"]


def test_counts_typos_and_lost_ticks():
    text = ("the votes were cast as follows:- FOR: 2:- Carr, S. Smith AGAINST: 1:- Andrews ABTENTIONS: 1:- Markham "
            "1. County Council RESOLVED")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4"], "against": ["6"], "abstain": ["5"]}
    text = "A recorded vote was held: For:?Carr; Smith (2) Against:?(0) Abstain:? Andrews (1) ? The motion was CARRIED."
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4"], "abstain": ["6"]}


def test_list_ends_at_next_sentence():
    text = ("In Favour of the amendment – Councillors J. Carr, S. Smith. Against the amendment – Councillors K. Andrews, "
            "A. Markham. The vote on the amendment was not carried.")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4"], "against": ["6", "5"]}


def test_voting_to_abstain():
    text = ("Members Voting FOR the Motion: Councillors Jo Carr (1). Members voting AGAINST the Motion: Councillors Sam "
            "Smith and Kate Andrews (2). Members voting to ABSTAIN on the Motion: Councillor Alan Markham (1).")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3"], "against": ["4", "6"], "abstain": ["5"]}


def test_election_of_a_person_is_not_a_motion_vote():
    assert votes.parse("For Councillor Sam Smith", MEMBERS) == []
    text = ("A recorded vote was taken. FOR COUNCILLOR SMITH: Councillors Carr and Andrews (2). FOR COUNCILLOR "
            "MARKHAM: Councillors Markham (1). ABSTENTIONS: None (0).")
    assert votes.parse(text, MEMBERS) == []


def test_list_ends_before_voting_figures():
    text = ("FOR: Councillors Carr and Smith (2). AGAINST: Councillor Andrews (1). ABSTENTIONS: Councillor Markham (1). "
            "(Voting figures: 2 for, 1 against, 1 abstention).")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4"], "against": ["6"], "abstain": ["5"]}


def test_roles_that_are_not_councillors():
    from councils.extract import is_councillor

    assert all(is_councillor(r) for r in ["Committee Member", "Chair", "The Mayor", "Vice-Chair", "Leader",
                                          "Portfolio Holder", "Substitute", "Councillor Also Present"])
    assert not any(is_councillor(r) for r in ["Officer", "Committee Officer", "Democratic Services Officer", "Public",
                                              "Invitees", "Invitee/Observer", "Guest", "Co-Optee", "Council Staff",
                                              "Church Representative", "Independent Member", "Committee Clerk"])


TOWN = [
    Member("21", "Councillor Ed Foley", "Deputy Mayor"),
    Member("22", "Councillor Janice Howard", "Mayor"),
    Member("23", "Councillor Tom Barlow", "Committee Member"),
    Member("24", "Councillor Ann Williams", "Committee Member"),
    Member("25", "Councillor Jo Bailey", "Committee Member"),
    Member("26", "Councillor Mo Kohler", "Committee Member"),
    Member("27", "Councillor Sue Ward", "Committee Member"),
    Member("28", "Councillor Ian Gill", "Committee Member"),
    Member("29", "Councillor Al Leigh MBE", "Committee Member"),
]


def test_not_voting_ends_a_list_and_a_named_role_counts_once():
    text = ("The Mayor called for a roll-call vote on the amendment. Voting was as follows: Votes in favour: "
            "Councillors Barlow, the Deputy Mayor, Councillor Ed Foley and Williams (3) Votes against: Councillors "
            "Ward and the Mayor, Councillor Janice Howard (2) Not voting: Councillors Bailey and Kohler (2) "
            "The Mayor declared the amendment to be lost.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "21", "24"], "against": ["27", "22"]}
    assert {v.outcome for v in found} == {"lost"}


def test_totals_after_each_list_do_not_split_the_vote():
    text = ("A recorded vote was taken. Those for the amendment: Barlow and Williams Those voting FOR – 2 Those voting "
            "against the amendment: Ward and Bailey. Those voting AGAINST – 2 ABSTENTIONS – 0 Upon being put to the "
            "vote, the amendment was lost.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "24"], "against": ["27", "25"]}
    assert len({v.block for v in found}) == 1


def test_counts_first_then_one_list_belongs_to_the_side_with_that_count():
    text = ("A vote was taken on the Substantive Motion, where there appeared – For - 3 Against - 0 Abstentions - 0 "
            "Barlow, Ward, Bailey The Substantive Motion was carried.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "27", "25"]}


def test_long_heading_up_to_its_colon():
    text = ("A recorded vote was then taken: For the Cabinet recommendations to Council as set out in the minutes "
            "of that meeting: Councillors Barlow, Ward, Williams (3) Against the Cabinet recommendations to Council: "
            "None (0) Abstentions: Councillors Gill, Kohler (2) With more councillors voting for than against, the "
            "resolution was carried.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "27", "24"], "abstain": ["28", "26"]}
    assert {v.outcome for v in found} == {"carried"}


def test_list_ends_at_a_new_sentence_and_outcome_before_the_vote_wins_over_a_later_one():
    text = ("The amendment was put to the vote and was lost. The voting on the amendment was as follows: In favour "
            "(2) Councillors Barlow and Williams. Against (2) Councillors Ward and Kohler. Abstentions (1) "
            "Councillor Gill. The proposed motion was then put to the meeting and was carried.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "24"], "against": ["27", "26"], "abstain": ["28"]}
    assert {v.outcome for v in found} == {"lost"}


def test_outcome_straight_after_and_honours_split_by_columns():
    text = ("Following the debate, the voting was as follows. For (3) Mr Barlow, Mr A Leigh, MBE, Ms Ward "
            "Against (1) Mrs Williams Abstain (0) Motion Carried. RESOLVED that the motion be agreed.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "29", "27"], "against": ["24"]}
    assert {v.outcome for v in found} == {"carried"}


def test_worshipful_mayor_absent_and_voting_without_those():
    text = ("Voting for the motion: Councilors T. Barlow, A. Williams. Voting against the motion: His Worshipful "
            "the Mayor Councillor Janice Howard, Ward. Absent: Councillors Gill and Kohler.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["22", "27"]}


def test_deputy_mayor_in_brackets_is_not_the_mayor():
    text = ("For the Amendment (2) - Councillors Barlow and Williams. Against the Amendment (2) - The Deputy Lord "
            "Mayor (Councillor Ed Foley) and Councillor Ward. Abstentions (1) - The Lord Mayor.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["21", "27"], "abstain": ["22"]}


def test_count_then_cllr_without_a_colon():
    text = ("The amendment was put to a recorded vote. (a) For the amendment – 2 Cllr Barlow and Cllr Williams. "
            "(b) Against the amendment - 1 Cllr Ward. (c) Abstentions – 1 Cllr Gill. 46.4 The amendment was lost.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "24"], "against": ["27"], "abstain": ["28"]}
    assert {v.outcome for v in found} == {"lost"}


def test_titles_with_full_stops_are_not_sentence_ends():
    text = "For: Mrs. Williams, Mr. T Barlow. Against: Cllr. Ward. Total against: 1 Present not voting: Gill."
    assert by_side(votes.parse(text, TOWN)) == {"for": ["24", "23"], "against": ["27"]}


def test_one_member_recorded_after_the_lists():
    text = ("The following members voted in favour of the motion: Councillor Tom Barlow Councillor Ann Williams ? "
            "The following members voted against the motion: ? Councillor Sue Ward Councillor Mo Kohler ? The Mayor "
            "abstained from voting. Following the vote, the motion was declared LOST.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "24"], "against": ["27", "26"], "abstain": ["22"]}
    assert {v.outcome for v in found} == {"lost"}
    text = ("For: Councillors Barlow and Williams. Against: Councillor Ward. Councillor Gill voted against. "
            "The amendment was carried.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["27", "28"]}


def test_years_are_not_headings():
    text = ("The budget for 2023-2027 was moved. A recorded vote was taken. For: Councillors Barlow and Williams. "
            "Against: Councillor Ward.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["27"]}


def test_both_lists_after_both_headings_are_not_read():
    text = ("The votes recorded were as follows: For the Motion (3) Against the Motion (1) Councillors Barlow, "
            "Williams, Kohler and the Mayor Councillors Ward Abstained (0) The motion was carried.")
    assert votes.parse(text, TOWN) == []


def test_surname_first_square_counts_and_mayor_in_brackets():
    text = ("FOR (2) Barlow T, Williams A. AGAINST (1) Councillor Janice Howard (Mayor). Members abstaining from the "
            "vote. Councillors Ward and Gill [2] There were no other votes.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["22"], "abstain": ["27", "28"]}


def test_count_then_full_stop():
    text = ("FOR the Amendment (2): Barlow and Williams. AGAINST the Amendment (2). Ward and Gill. ABSTENTIONS (0): "
            "The Amendment on being put, was declared LOST.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["27", "28"]}


def test_column_table_with_surname_first_cells_and_its_flattened_text():
    tables = [[["FOR", "AGAINST", "ABSTAIN"], ["BARLOW, Tom", "WARD, Sue", "GILL, Ian"], ["WILLIAMS, Ann", "", ""]]]
    found = votes.parse_tables(tables, TOWN)
    assert by_side(found) == {"for": ["23", "24"], "against": ["27"], "abstain": ["28"]}
    text = "Councillors voted as follows for the amendment: FOR AGAINST ABSTAIN BARLOW, Tom WARD, Sue GILL, Ian"
    assert votes.parse(text, TOWN) == []


def test_heading_naming_the_question_needs_no_colon():
    text = ("A recorded vote was taken as follows: For the motion: Councillors Barlow and Williams. Against the motion "
            "Councillors Ward and Gill. The motion was declared carried.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["27", "28"]}


def test_full_stop_for_a_comma_inside_a_list():
    """Found by the 100-vote check (docs/PILOT.md): "Holroyd. Howarth" dropped Howarth."""
    from councils.parse.votes import split_names

    assert split_names("The Mayor; Councillors Heslop, Holroyd. Howarth, C. L. B. Hughes and Wright") == \
        ["The Mayor", "Heslop", "Holroyd", "Howarth", "C. L. B. Hughes", "Wright"]
    assert split_names("Barnard, Smith. Total, and Jones") == ["Barnard", "Smith", "Jones"]
    assert split_names("Barnard, D Birkinshaw and T Spencer. Total") == ["Barnard", "D Birkinshaw", "T Spencer"]


# Found by the 100-vote check (docs/PILOT.md): each of these put members on the wrong side, or read a vote that
# wasn't there.

def test_side_given_after_the_names():
    text = ("A recorded vote was requested. Those voting for recommendations (1) and (2) were Councillors Carr, Smith "
            "and Markham (3). Councillor Andrews voted against the recommendations (1). Councillors P Birkinshaw and "
            "D Birkinshaw abstained from voting (2). The Committee RESOLVED that the report be noted.")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4", "5"], "against": ["6"], "abstain": ["1", "2"]}
    text = ("Those voting for were Councillors Carr, Smith and Andrews [3]. No Councillors voted against the "
            "recommendations. Councillors Markham and Lowe-Flello abstained from voting [2]. The Council RESOLVED.")
    assert by_side(votes.parse(text, MEMBERS)) == {"for": ["3", "4", "6"], "abstain": ["5", "7"]}


def test_none_and_absent_are_not_votes():
    text = ("the vote on this resolution was recorded as follows: For the Motion: Councillor Barlow Councillor Williams "
            "Councillor Bailey Against the motion None Abstentions Councillor Ian Gill Absent: Councillors Ward and "
            "Kohler.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24", "25"], "abstain": ["28"]}


def test_abstentions_heading_without_a_colon():
    text = ("For: Tom Barlow and Ann Williams Against: Jo Bailey and Sue Ward Abstentions Ian Gill The AMENDMENT was "
            "therefore LOST.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["25", "27"], "abstain": ["28"]}


def test_names_without_commas_between_them():
    text = "For (3): Barlow, Williams Bailey. Against (2): Ward: Kohler. The motion was carried."
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24", "25"], "against": ["27", "26"]}


def test_count_that_disagrees_with_the_names_leaves_the_vote_out():
    text = "For (3): Barlow and Williams. Against (1): Ward. The motion was carried."
    assert votes.parse(text, TOWN) == []
    text = ("Councillors Barlow, Williams and Bailey voted in favour of the recommendations. Cllr Ward and Kohler "
            "voted against the recommendations. With 4 in favour and 2 voting against it was RESOLVED.")
    assert votes.parse(text, TOWN) == []


def test_a_count_of_members_is_not_the_names_before_it():
    text = ("Council considered a motion in the names of Cllr Tom Barlow, Cllr Ann Williams and Cllr Jo Bailey The "
            "motion was moved by Councillor Barlow and on being put; with 45 members voting for; 1 member voting "
            "against and the Mayor and six members abstaining, the Mayor declared the motion carried.")
    assert votes.parse(text, TOWN) == []


def test_role_written_before_the_councillor_and_an_elected_mayor():
    members = TOWN + [Member("30", "Mayor Ros Jones", "Elected Mayor")]
    text = ("a recorded vote was taken, which was declared as follows:- For - 4 The Chair of Council, Councillor Tom "
            "Barlow, the Mayor of Doncaster, Ros Jones, and Councillors Ann Williams and Jo Bailey. Against - 0 "
            "Abstain – 1 Councillor Ian Gill. The recommendations were declared CARRIED.")
    assert by_side(votes.parse(text, members)) == {"for": ["23", "30", "24", "25"], "abstain": ["28"]}


def test_table_inside_a_table_is_not_read_twice():
    rows = [["For", "Against", "Abstention"],
            ["Councillor Barlow\n\n\nCouncillor Williams", "Councillor Ward", ""],
            ["Councillor Barlow"], ["Councillor Williams"], ["Councillor Ward"]]
    assert by_side(votes.parse_tables([rows], TOWN)) == {"for": ["23", "24"], "against": ["27"]}
    clash = [["For", "Against", "Abstention"], ["Councillor Barlow", "Councillor Ward", ""],
             ["Councillor Ward", "", ""]]
    assert votes.parse_tables([clash], TOWN) == []


def test_side_given_after_the_names_with_were_or_voting():
    """Found by the second 100-vote check (docs/PILOT.md)."""
    text = ("Cllrs: Barlow, Williams, Bailey, were in favour. Cllrs: Ward, Kohler, were against With 3 in favour and 2 "
            "against, it was RESOLVED to accept the report.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24", "25"], "against": ["27", "26"]}
    text = ("For the Amendment:- T Barlow; Williams, Bailey, voting for; Ward, Kohler and Gill voting against. The "
            "amendment was lost.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24", "25"], "against": ["27", "26", "28"]}


def test_a_vote_with_no_for_side_is_left_out():
    text = "Against: Councillors Ward and Kohler. Abstain: Councillor Gill. The motion was carried."
    assert votes.parse(text, TOWN) == []


def test_misspelt_abstentions_and_a_bare_total():
    """Found by the third 100-vote check (docs/PILOT.md)."""
    text = ("For: Councillors Barlow and Williams (2) Against: Councillors Ward and Kohler (2) Abstenions Councillors "
            "Bailey and Gill. The amendment fell.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["27", "26"], "abstain": ["25", "28"]}
    text = ("For the motion: Councillors Barlow, Williams – total 2. Against the motion: Councillors Ward - total 1. "
            "Abstentions: None")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"], "against": ["27"]}
    text = "For the Motion – Barlow and Williams (2) Against the Motion – (0) Motion Carried."
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24"]}


def test_aldermen_in_northern_ireland():
    text = ("For (3): Aldermen Barlow and Williams and Councillor Bailey. Against (1): Alderman Ward. The motion was "
            "carried.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24", "25"], "against": ["27"]}


def test_full_council_named_after_the_council():
    """Scotland's full councils are titled with the council's own name ("Aberdeenshire Council")."""
    from councils.committees import kind

    assert kind("Aberdeenshire Council", "S12000034") == "council"
    assert kind("The City of Edinburgh Council", "S12000036") == "council"
    assert kind("Aberdeenshire Council", "S12000036") is None


def test_scottish_and_northern_irish_party_labels():
    from councils.parse.parties import normalise

    for label, code in [("SNP", "SNP"), ("SLD", "LD"), ("SLDFT", "LD"), ("LCo-op", "LAB"), ("AL", "APNI"),
                        ("PBPA", "PBP"), ("PUP", "PUP"), ("SF", "SF"), ("Sinn Féin", "SF"), ("GP", "GRN"),
                        ("Scottish Conservative and Unionist", "CON")]:
        assert normalise(label) == code, label


def test_scottish_division_between_a_motion_and_an_amendment():
    """Edinburgh: "(For the motion (as adjusted): Councillors ... For the amendment: Councillors ...)"."""
    text = ("Voting For the motion (as adjusted) For the amendment - - 3 votes 2 votes (For the motion (as adjusted): "
            "Councillors Barlow, Williams and Bailey. For the amendment: Councillors Ward and Kohler.) Decision To "
            "approve the adjusted motion.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "24", "25"], "against": ["27", "26"]}
    assert {v.question for v in found} == {votes.MOTION_OR_AMENDMENT}
    plain = votes.parse("For the motion: Councillors Barlow and Williams. Against the motion: Councillor Ward.", TOWN)
    assert {v.question for v in plain} == {"motion"}


def test_a_division_with_more_than_two_options_is_left_out():
    """Edinburgh: "For the Motion: ... For Amendment 1: ... For Amendment 2: ..." can't be shown as two sides."""
    text = ("The voting was as follows: (For the Motion: Councillors Barlow and Williams. For Amendment 1: Councillors "
            "Bailey and Gill. For Amendment 2: Councillors Ward and Kohler.) Decision To approve the motion.")
    assert votes.parse(text, TOWN) == []
    text = ("The voting was as follows: (For the Motion (as adjusted): Councillors Barlow, Williams and Bailey. For "
            "Amendment 2: Councillors Ward and Kohler.) Decision To approve the motion.")
    found = votes.parse(text, TOWN)
    assert by_side(found) == {"for": ["23", "24", "25"], "against": ["27", "26"]}
    assert {v.question for v in found} == {votes.MOTION_OR_AMENDMENT}


def test_an_amendments_number_is_not_its_count():
    text = ("The voting was as follows: (For the motion: Councillors Barlow, Williams and Bailey. For Amendment 1: "
            "Councillors Ward and Kohler.) Decision To approve the motion.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24", "25"], "against": ["27", "26"]}


def test_a_vote_between_two_amendments_is_left_out():
    text = ("Second vote, between the amendments. The voting was as follows: (For Amendment 1: Councillors Barlow and "
            "Williams. For Amendment 2: Councillors Ward and Kohler.) Decision To approve Amendment 1.")
    assert votes.parse(text, TOWN) == []


def test_a_lost_space_before_amendment():
    text = ("(For the Motion (as adjusted): Councillors Barlow, Williams and Bailey. ForAmendment 2: Councillors Ward "
            "and Kohler.) Decision To approve the motion.")
    assert by_side(votes.parse(text, TOWN)) == {"for": ["23", "24", "25"], "against": ["27", "26"]}


SUNDERLAND = [Member(str(i), f"Councillor {n}", "") for i, n in enumerate(
    ["A Atkinson", "B Ball", "C Beck", "E Gibson", "P Gibson", "D Appleby", "M Dixon", "K Kelly"])]


def test_one_member_to_a_line_keeps_each_name():
    text = ("Upon being put to the vote the motion was carried with 5 Members voting in favour:-\n"
            "Councillors Atkinson\nBall\nBeck\n\nGibson, E.\nGibson, P.\n"
            "And 2 Members voting against:-\nCouncillors Appleby\n\nDixon, M\n(Following the declaration")
    found = votes.parse(votes.line_lists(text), SUNDERLAND)
    assert sorted(v.name for v in found if v.side == "for") == ["Atkinson", "Ball", "Beck", "E. Gibson", "P. Gibson"]
    assert sorted(v.name for v in found if v.side == "against") == ["Appleby", "M Dixon"]


def test_a_count_before_the_heading_must_match_the_names():
    # "with 5 voting in favour" but four names read: a name was lost, so the vote is left out
    text = ("The motion was carried with 5 Members voting in favour:- Councillors Atkinson, Ball, Beck, Kelly "
            "and 2 Members voting against:- Councillors Appleby and M Dixon.")
    assert votes.parse(text, SUNDERLAND) == []


def test_a_spelled_count_is_read():
    text = ("Upon being put to the vote, with four Members voting in favour:- Councillors Atkinson, Ball, Beck, Kelly. "
            "Two Members voted against:- Councillors Appleby and M Dixon.")
    found = votes.parse(text, SUNDERLAND)
    assert len([v for v in found if v.side == "for"]) == 4 and len([v for v in found if v.side == "against"]) == 2


def test_the_next_sides_count_is_not_a_name():
    text = ("The amendment was lost by: 3 votes in favour: Councillors Atkinson, Ball, Kelly To 2 votes against: "
            "Councillors Appleby, M Dixon. The motion was then put.")
    found = votes.parse(text, SUNDERLAND)
    assert sorted(v.name for v in found if v.side == "for") == ["Atkinson", "Ball", "Kelly"]


def test_a_thousands_comma_is_no_count():
    text = ("Revised Savings 9,539 32,835 For the Amendment: Councillors Atkinson, Ball and Kelly. "
            "Against the Amendment: Councillors Appleby and M Dixon.")
    assert len(votes.parse(text, SUNDERLAND)) == 5


def test_declarations_by_members_named_by_title():
    """Shetland (and Kent, Rutland) name councillors by title: "Mr G Smith, Mr T Smith and Ms Macdonald declared an
    interest". Only councillors at the meeting are read, since an officer can be "Mr" too."""
    ms = [Member("1", "Gary Smith", ""), Member("2", "Theo Smith", ""), Member("3", "Catherine Macdonald", ""),
          Member("4", "Andrew McGuire", ""), Member("5", "Ann Scott", "")]
    found = declarations.parse("Declarations of Interest Mr G Smith, Mr T Smith and Ms Macdonald declared an interest "
                               "in Item 5, as Members of the Shetland College Board.", ms)
    assert [(d.name, d.member_id) for d in found] == [("Mr G Smith", "1"), ("Mr T Smith", "2"), ("Ms Macdonald", "3")]
    assert declarations.parse("Mr Jonathan Belton, Executive Manager, declared an interest in item 3.", ms) == []
    # a buyer's name before the councillor's is not part of the declaration (West Lothian)
    found = declarations.parse("Item 6 - Proposed Sale of Land to Mr Stewart Councillor Andrew McGuire declared an "
                               "interest in that he had engaged in discussions.", ms)
    assert [d.member_id for d in found] == ["4"]
    # "Councillor Mrs Scott" is read once
    assert len(declarations.parse("Councillor Mrs Scott declared a personal interest in item 4.", ms)) == 1


# Budget votes set out in English councils' minutes, from the check of 27 councils with minutes but no named votes
# (December 2026; docs/DECISIONS.md, 50). Short excerpts of the real minutes, councillors' names only.

def _html_table(rows, head=""):
    return "<table>" + head + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + \
        "</table>"


def test_a_table_of_marks_whose_name_takes_several_cells_and_goes_on_after_a_page_break():
    """Barnet, 4 March 2025: "Councillor" heads the number, first name, surname and party; the table is split in two,
    the second half with no heading, and a row of totals at its foot."""
    from councils.parse.minutes import vote_tables

    members = [Member("1", "Councillor Ernest Ambe", ""), Member("2", "Councillor Sue Baker", ""),
               Member("3", "Councillor Dean Cohen", ""), Member("4", "Councillor Tony Vourou", "Mayor")]
    head = ('<tr><td colspan="4">Councillor</td><td>For</td><td>Against</td><td>Not Voting</td>'
            '<td>Absent</td></tr>')
    first = _html_table([["1", "Ernest", "AMBE", "L", "", "", "", "X"], ["2", "Sue", "BAKER", "L", "X", "", "", ""],
                         ["3", "Dean", "COHEN", "C", "", "X", "", ""]], head)
    rest = [["4", "Mayor<br>\nTony", "Vourou", "L", "X", "", "", ""], ["5", "Abe", "CARR", "L", "X", "", "", ""],
            ["6", "Jo", "LEE", "C", "", "", "X", ""]]
    tables = vote_tables(f"<p>A recorded vote.</p>{first}<p>&nbsp;</p>{_html_table(rest + [['Total', '3', '1', '', '1']])}")
    assert len(tables) == 1 and len(tables[0]) == 8         # the second half read as part of the first
    found = votes.parse_tables(tables, members)
    assert {(v.name, v.side, v.member_id) for v in found} == {
        ("Sue BAKER", "for", "2"), ("Dean COHEN", "against", "3"), ("Mayor Tony Vourou", "for", "4"),
        ("Abe CARR", "for", "")}
    # the table's own totals differ from its marks (Barnet's 2025 table marks 37 for under a total of 36): left out
    wrong = vote_tables(first + _html_table(rest + [["Total", "2", "2", "", "1"]]))
    assert votes.parse_tables(wrong, members) == []


def test_a_table_of_marks_in_two_halves_side_by_side():
    """Mid Sussex, 26 February 2025: "Surname, First name | For | Against | Abstain", twice to a row."""
    members = [Member("1", "Malcolm Avery", ""), Member("2", "Simon Hicks", ""), Member("3", "Richard Bates", ""),
               Member("4", "Margaret Belsey", "")]
    rows = [["", "For", "Against", "Abstain", "", "For", "Against", "Abstain"],
            ["Avery, Malcolm", "Y", "", "", "Hicks, Simon", "", "Y", ""],
            ["Bates, Richard", "", "", "Y", "Belsey,\nMargaret", "Y", "", ""]]
    text = "The Chairman took Members to a recorded vote which failed, with 2 for, 1 against and 1 abstentions."
    found = votes.parse_tables([rows], members, text=text)
    assert by_side(found) == {"for": ["1", "4"], "against": ["2"], "abstain": ["3"]}
    # a total in the minutes' words that the table doesn't agree with leaves the table out
    assert votes.parse_tables([rows], members, text="which failed, with 3 for, 1 against and 0 abstentions.") == []


def test_a_column_for_each_side_headed_for_the_motion():
    """Gravesham, 25 February 2025: the Mayor and Deputy Mayor on lines of their own, then "Cllrs:" and a list."""
    members = [Member("1", "Cllr Derek Ashenden", ""), Member("2", "Cllr Helen Ashenden", ""),
               Member("3", "Cllr Gurdip Bungar", ""), Member("4", "Cllr Conor O'Malley", "")]
    rows = [["For the motion", "Against the\nmotion", "Abstain"],
            ["The Worshipful the Mayor\nThe Deputy Mayor\n \nCllrs: D Ashenden, H Ashenden,\nBungar and O’Malley.",
             "None.", "None."]]
    found = votes.parse_tables([rows], members)
    assert [(v.name, v.member_id) for v in found] == [("The Worshipful the Mayor", ""), ("The Deputy Mayor", ""),
                                                      ("D Ashenden", "1"), ("H Ashenden", "2"), ("Bungar", "3"),
                                                      ("O'Malley", "4")]
    assert {v.side for v in found} == {"for"}


def test_a_table_of_names_each_with_its_vote_in_words():
    """Tower Hamlets, 26 February 2025: no heading row, a role after a name, and the result at the foot."""
    from councils.parse.minutes import vote_tables

    members = [Member("1", "Mayor Lutfur Rahman", ""), Member("2", "Councillor Sirajul Islam", ""),
               Member("3", "Councillor Kabir Ahmed", ""), Member("4", "Councillor Saif Uddin Khaled", ""),
               Member("5", "Councillor Faroque Ahmed", "")]
    rows = [["Results of Vote on Amendment moved by Councillor Marc Francis (Labour Group)"],
            ["Mayor Lutfur Rahman", "Against"], ["Councillor Sirajul\nIslam", "For"],
            ["Councillor Faroque\nAhmed", "For"], ["Councillor Kabir Ahmed", "Against"],
            ["Councillor Saif Uddin Khaled (The\nSpeaker of the Council)", "Abstain"], ["RESULT", "FALLS"]]
    assert len(vote_tables(_html_table(rows))) == 1
    found = votes.parse_tables([rows], members)
    assert by_side(found) == {"against": ["1", "3"], "for": ["2", "5"], "abstain": ["4"]}


def test_two_members_to_a_row_written_surname_first():
    """Oldham, 6 March 2025: "Adams Christine | APOLOGIES | Hussain Junaid | AGAINST", the totals given after."""
    members = [Member("1", "Christine Adams", ""), Member("2", "Junaid Hussain", ""), Member("3", "Shoab Akhtar", ""),
               Member("4", "Sajed Hussain", ""), Member("5", "Sam Al-Hamdani", ""),
               Member("6", "Zahid Chauhan", "Mayor"), Member("7", "Nyla Ibrahim", ""), Member("8", "Mohon Ali", "")]
    rows = [["COUNCILLOR", "", "COUNCILLOR", ""], ["Adams Christine", "APOLOGIES", "Hussain Junaid", "AGAINST"],
            ["Akhtar Shoab", "FOR", "Hussain Sajed", "AGAINST"], ["Al-Hamdani Sam", "FOR", "Ibrahim Nyla", "ABSENT"],
            ["Ali Mohon", "AGAINST", "", ""], ["Chauhan Zahid\n(MAYOR)", "AGAINST", "", ""]]
    text = ("On a recorded VOTE being taken 2 VOTES were cast in FAVOUR of the AMENDMENT with 4 VOTES cast AGAINST and "
            "there were 0 ABSTENTIONS. The AMENDMENT was therefore LOST.")
    found = votes.parse_tables([rows], members, text=text)
    assert by_side(found) == {"against": ["8", "6", "2", "4"], "for": ["3", "5"]}     # column by column
    # the minutes' words give other totals: the table, or how it was read, is wrong
    assert votes.parse_tables([rows], members, text=text.replace("4 VOTES cast", "5 VOTES cast")) == []


def test_a_name_surname_first_matches_only_a_whole_name():
    matcher = votes.Matcher([Member("1", "Christine Adams", ""), Member("2", "John Hussain", "")])
    assert matcher.match("Adams Christine") == "1"
    assert matcher.match("Hussain Peter") == "" and matcher.match("Hussain") == "2"


def test_one_member_to_a_line_voting_in_support():
    """Staffordshire, 13 February 2025: full names a line each, honours after a comma, a name broken over two lines,
    and "Those Members" before each heading."""
    members = [Member("1", "Jak Abrahams", ""), Member("2", "Philip Atkins, OBE", ""), Member("3", "Tina Clements", ""),
               Member("4", "Arshad Afsar", ""), Member("5", "Syed Hussain", ""), Member("6", "Charlotte Atkins", "")]
    text = ("the Chairman called for a named vote to be taken in relation to the approval of the recommendations "
            "contained in the report, the result of which was as\nfollows:\nThose Members voting in support of the\n"
            "recommendations:\nJak Abrahams\nPhilip Atkins, OBE\nTina Clements\nThose Members voting against\n"
            "the recommendations: Nil\nThose Members abstaining from voting:\nArshad\nAfsar\nSyed Hussain\n"
            "Charlotte Atkins\nResolved –")
    found = votes.parse(text, members)
    assert by_side(found) == {"for": ["1", "2", "3"], "abstain": ["4", "5", "6"]}
    # a run of lines that aren't all members' whole names is left as it was
    assert votes.member_lines("Jak Abrahams\nThe Leader\nTina Clements", members) == \
        "Jak Abrahams\nThe Leader\nTina Clements"


# A vote with names on one side only, and what the minutes say of the others (from real minutes, the names shortened)
_FOR_ONLY = {"for": 3, "against": 0, "abstain": 0}


def test_the_sides_the_minutes_say_had_no_votes():
    said = votes.sides_said_empty
    # Pembrokeshire, a roll call in its decision record
    assert said("The vote, undertaken by way of a roll call, was carried. The votes were recorded as follows: For "
                "the Motion: Councillors Tessa Hodgson, Jon Harvey and Jacob Williams [3] There were no votes against "
                "or abstentions. DECISION (a) That the report be noted.", _FOR_ONLY) == {"against", "abstain"}
    # headings with nothing after them, written several ways
    for words in ("Against: None. (0) Abstentions: None. (0).", "Against (0): None. Abstained (0): None.",
                  "Against (0) Abstain (0) R4. That the", "Against 0 votes Abstain 0 votes Council resolved to:",
                  "Against: (0 total) - No votes Abstain: (0 total) - No votes Total votes cast: 3",
                  "Members voting against the motion: 0 Total: 0 Members abstaining: 0 Total: 0",
                  "(b) Against the motion – 0 (c) Abstentions – 0 86.3 The motion was carried.",
                  "AGAINST: NONE ABSTENTIONS: NONE The Motion was CARRIED",
                  "Those against:- None. Those abstaining:- None. The vote was carried, unanimously.",
                  "No Councillors voted against and no Councillors abstained from voting."):
        text = f"A recorded vote was taken. For: Councillors Hodgson, Harvey and Williams (3). {words}"
        assert said(text, _FOR_ONLY) == {"against", "abstain"}, words
    # unanimous, and nem con: no one against, and abstentions only if the minutes say so
    assert said("A recorded vote was taken. For: Councillors Hodgson, Harvey and Williams. Accordingly the Speaker "
                "declared the motion to be carried unanimously.", _FOR_ONLY) == {"against"}
    # a total in words that agrees with the names read, said before the list
    assert said("On a vote, the recommendation was won (3 for and 0 against with no abstentions). Those Members "
                "voting for the motion:- Councillors Hodgson, Harvey and Williams.", _FOR_ONLY) == {"against"}
    # a table has a column for every side
    assert said("For | Against | Abstain … (3 members)", _FOR_ONLY) == {"against", "abstain"}


def test_a_side_not_read_is_not_taken_to_have_had_no_votes():
    said, read = votes.sides_said_empty, votes.all_sides_read
    lead = "A recorded vote was taken. For Councillors Hodgson, Harvey and Williams – 3 votes "
    # an abstention given by name, but not read: no one against, and the vote still has a side unread
    text = lead + "Against 0 votes Abstain Councillor Neall – 1 vote Council resolved to agree the motion."
    assert said(text, _FOR_ONLY) == {"against"} and not read(text, _FOR_ONLY)
    # nothing said of the others
    assert not read("For the motion: Councillors Hodgson, Harvey and Williams. The Lord Mayor declared the motion "
                    "carried.", _FOR_ONLY)
    assert not read(lead + "Against 8 Members Councillors Bacon, Betts and Bishop.", _FOR_ONLY)
    # "unanimous" said only of another question, before the vote's own sentence
    assert not read("The minutes were agreed unanimously. A recorded vote on the motion: For: Councillors Hodgson, "
                    "Harvey and Williams. The motion was carried.", _FOR_ONLY)
    assert not read("A recorded vote was taken. For: Councillors Hodgson, Harvey and Williams. The vote was not "
                    "unanimous.", _FOR_ONLY)
    # a count given for the side read that isn't the number of names read: the vote was read wrongly
    assert said("The result of the vote was FOR – 71 Members; AGAINST – 0 Members; ABSTENTIONS – 0 Members. "
                "Although Councillor Sophie Wilson voted for, she abstained on Part 7.",
                {"for": 1, "against": 0, "abstain": 0}) == set()
    # abstentions not mentioned at all are none, as for a vote with names on two sides
    assert read(lead + "Against: None. The motion was carried.", _FOR_ONLY)


# Birmingham's CMIS minutes (2022 onwards): first name and surname, no commas, set out in columns apart by runs of
# spaces; a heading with an ordinal and the count in brackets and no colon; the page's "OFFICIAL" marking broken over
# a page break; two columns run together where the gap was lost; two abstentions under a heading that counts them.
BIRMINGHAM = [Member(str(n), f"Councillor {name}", "Councillor") for n, name in enumerate([
    "Robert Alden", "Rick Payne", "Timothy Huxtable", "Adrian Delaney", "Bruce Lines", "Debbie Clancy",
    "Narinder Kaur Kooner", "Raqeeb Aziz", "Sir Albert Bore", "Julien Pritchard", "Rob Grant", "Paul Tilsley"], 1)]


def test_birmingham_columns_without_commas():
    text = ("Here upon a poll being demanded the voting was as follows:- \n\n"
            "                       For the First Amendment (6) \n\n"
            "Robert Alden          Rick Payne                    Timothy Huxtable  \n"
            "Adrian Delaney      Bruce Lines                    \n\nOFF8\nICIAL \n\n \n \n"
            "Debbie Clancy \n\n"
            "                         Against the First Amendment (4) \n\n"
            "Narinder Kaur Kooner Raqeeb Aziz                    Sir Albert Bore  \n"
            "                                             Paul Tilsley  \nOFFICIAL \n\n"
            "                                                                      Abstentions (2) \n\n"
            "Julien Pritchard \nRob Grant  \n\n"
            "The amendment was lost. \n")
    # as read from the PDF, and as stored: gaps closed up to single spaces, no blank lines (documents.split_into_items)
    stored = re.sub(r"\n{2,}", "\n", re.sub(r"[ \t]+", " ", text))
    for minutes in (text, stored):
        found = votes.parse(minutes, BIRMINGHAM)
        assert by_side(found) == {"for": ["1", "2", "3", "4", "5", "6"], "against": ["7", "8", "9", "12"],
                                  "abstain": ["10", "11"]}
        assert {v.question for v in found} == {"amendment"}
        assert {v.outcome for v in found} == {"lost"}
        assert all("OFF" not in v.name and "ICIAL" not in v.name for v in found)


def test_columns_need_every_cell_to_be_a_member():
    # a line whose cells aren't all members' whole names is left as it is, and so is a cell that could be split
    # into two names more than one way or not at all
    text = "Robert Alden          the Lord Mayor  \nRick Payne\nTimothy Huxtable\n"
    assert votes.member_lines(text, BIRMINGHAM).startswith("Robert Alden          the Lord Mayor")
    lines = "Robert Alden Rick Payne Bruce Lines\nAdrian Delaney Debbie Clancy\n"
    assert votes.member_lines(lines, BIRMINGHAM).startswith(
        "Robert Alden, Rick Payne, Bruce Lines, Adrian Delaney, Debbie Clancy,")
    # a line that splits into members' names in two different ways is not read as names
    two_ways = [Member("1", "Councillor Ann Lee", "Councillor"), Member("2", "Councillor Park Jo Carr", "Councillor"),
                Member("3", "Councillor Ann Lee Park", "Councillor"), Member("4", "Councillor Jo Carr", "Councillor")]
    assert votes.member_lines("Ann Lee Park Jo Carr\nJo Carr\nAnn Lee\n", two_ways).startswith("Ann Lee Park Jo Carr\n")
