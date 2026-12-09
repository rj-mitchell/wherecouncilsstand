"""The parser fixes of the round approved on 8 December 2026 (the research plan's K8; docs/DECISIONS.md, 75), each
from a vote found wrong on the site or in the check before showing hidden votes again
(docs/research/unhide-check-2026-12.md). Each text is the minutes' own words, from the extract the site showed or the
council's own document; where a list is shortened, its printed counts are shortened with it. None of them may put a
councillor on a side the minutes don't (K2): where a layout can't be read safely, the vote is left out and counted."""

from councils.api import titles
from councils.parse import votes
from councils.parse.votes import Member, Vote


def members(*names: str) -> list[Member]:
    return [Member(n, n, "Committee Member") for n in names]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id or v.name)
    return out


def shown(found) -> str:
    counts = {s: sum(1 for v in found if v.side == s) for s in ("for", "against", "abstain")}
    return titles.outcome({"outcome": found[0].outcome, "counts": counts, "question": found[0].question})


# 1. Nuneaton and Bedworth: the page's number in a list, and two names with no comma

def test_a_page_number_between_dashes_inside_a_list_is_dropped_not_the_name_beside_it():
    # E07000219:1-20210421:minutes:5: "J. - 73 - Jackson" lost Jackson
    text = ("A vote was taken on the substantive motion: \n\nFOR: \n\nCouncillors:  J. Beaumont, D. Brown, J. \n\n"
            " \n \n \n\n - 73 - \n\nJackson, A. Llewellyn-Nash, C. Watkins, K. Wilson \n\nAGAINST  \n\n"
            "Councillors:  K. Kondakor, A. Sargeant, J. Sargeant \n\nThe motion was carried. \n\n")
    found = votes.parse(text, members("John Beaumont", "Dave Brown", "Julie Jackson", "Alan Llewellyn-Nash",
                                      "Clare Watkins", "Keith Wilson", "Keith Kondakor", "Andrew Sargeant",
                                      "Jill Sargeant"))
    assert sides(found) == {"for": ["John Beaumont", "Dave Brown", "Julie Jackson", "Alan Llewellyn-Nash",
                                    "Clare Watkins", "Keith Wilson"],
                            "against": ["Keith Kondakor", "Andrew Sargeant", "Jill Sargeant"]}
    assert {v.outcome for v in found} == {"carried"}


def test_a_page_number_run_into_the_date_of_the_page_header_is_dropped():
    # E07000219:1-20240221:minutes:0: "J.\n\nAddendum - Council - 17th April 202414\n- 74 -\n\nGutteridge"
    text = ("FOR: Councillors K. Kondakor, N. Phillips and M\n\nWright\n\nAGAINST: Councillors R. Baxter-Payne, "
            "C. Golby, M. Green, J.\n\nAddendum - Council - 17th April 202414\n- 74 -\n\nGutteridge, J. Hartshorn, "
            "and K. Wilson\n\nABSTENTIONS: None\n\nThe Labour Group budget amendment was lost\n\n")
    found = votes.parse(text, members("Keith Kondakor", "Neil Phillips", "Martin Wright", "Richard Baxter-Payne",
                                      "Chris Golby", "Michael Green", "John Gutteridge", "Jeff Hartshorn",
                                      "Keith Wilson"))
    assert sides(found)["against"] == ["Richard Baxter-Payne", "Chris Golby", "Michael Green", "John Gutteridge",
                                       "Jeff Hartshorn", "Keith Wilson"]


def test_two_names_with_initials_and_no_comma_are_two_members():
    # E07000219:1-20250219:minutes:3: "T. Venson C. Watkins" was one name
    text = ("FOR: Councillors M. Bird, D. Brown and K. Wilson \n\nAGAINST: Councillors J. Sheppard, T. Sheppard, "
            "C. Smith, T. Venson C. Watkins \nand M. Wright \n\nABSTENTIONS: None \n\nThe amendment was lost \n\n")
    found = votes.parse(text, members("Mike Bird", "Dave Brown", "Keith Wilson", "Jill Sheppard", "Tracey Sheppard",
                                      "Chris Smith", "Tom Venson", "Clare Watkins", "Michele Wright"))
    assert sides(found)["against"] == ["Jill Sheppard", "Tracey Sheppard", "Chris Smith", "Tom Venson",
                                       "Clare Watkins", "Michele Wright"]
    # ... and one member's initials are never split: "J.A. Jackson" is one name
    assert votes.split_names("J.A. Jackson, Mrs S Thornbury") == ["J.A. Jackson", "Mrs S Thornbury"]


def test_a_misspelt_abstentions_heading():
    # E07000219:1-20230913:minutes:0: "ASTENTIONS:" was read as part of the list against
    text = ("FOR: Councillors K. Kondakor and M. Wright \n\nAGAINST: Councillors R. Baxter-Payne, B. Beetham and "
            "K. Wilson \n\nASTENTIONS: Councillors J. Sheppard, T. Sheppard, E. Shiers, \nand C. Watkins \n\n"
            "The amendment was lost. \n\n")
    found = votes.parse(text, members("Keith Kondakor", "Michele Wright", "Richard Baxter-Payne", "Bob Beetham",
                                      "Keith Wilson", "Jill Sheppard", "Tracey Sheppard", "Eddie Shiers",
                                      "Clare Watkins"))
    assert sides(found)["against"] == ["Richard Baxter-Payne", "Bob Beetham", "Keith Wilson"]
    assert sides(found)["abstain"] == ["Jill Sheppard", "Tracey Sheppard", "Eddie Shiers", "Clare Watkins"]


# 2. Elections between nominees: left out, and counted

def test_an_election_between_two_nominees_is_left_out_and_counted_portsmouth():
    # E06000044:4636:19122 (17 May 2022): only the nominee was read, as voting for
    text = ("Two nominations for the role of Chair had\nbeen put forward. One nomination was\nfor Councillor Scott "
            "Payter-Harris and the other was for Councillor\nGeorge Madgwick.\nThe following\nmembers voted in favour "
            "of Councillor Payter-Harris\nCouncillor Yinka Adeniran\nCouncillor Matthew Atkins\nCouncillor Simon "
            "Bosher\nThe following\nmembers voted in favour of Councillor George Madgwick\nCouncillor Dave Ashmore\n"
            "Councillor Chris Attwell\nCouncillor Kimberly Barrett\n")
    refused: list[str] = []
    found = votes.parse(text, members("Scott Payter-Harris", "George Madgwick", "Yinka Adeniran", "Matthew Atkins",
                                      "Simon Bosher", "Dave Ashmore", "Chris Attwell", "Kimberly Barrett"),
                        refused=refused)
    assert found == []
    assert votes.ELECTION in refused


def test_an_election_with_a_side_for_each_nominee_is_left_out_warwickshire():
    # E10000031:4055:13524 (22 May 2025): "For Councillor Jerry Roodhouse: Councillor Steve Albon, ..."
    text = ("Vote:\nA recorded vote was held and the votes were as\nfollows:\nFor Councillor Jerry Roodhouse: "
            "Councillor\nSteve Albon, Councillor Sarah Boad.\nFor Councillor Adrian Warwick: Councillor Cliff Brown, "
            "Councillor George Cowcher.\nAbstentions: Councillor David Curtis.\n")
    refused: list[str] = []
    assert votes.parse(text, members("Steve Albon", "Sarah Boad", "Cliff Brown", "George Cowcher", "David Curtis"),
                       refused=refused) == []
    assert votes.ELECTION in refused


def test_an_election_decided_on_the_casting_vote_is_left_out_east_sussex():
    # E10000011:6347:40942 (21 May 2026): "Woolley" was read for, from the casting vote
    text = ("14.21 Voting was undertaken by roll call, the\nvotes being cast as follows:\nFOR THE APPOINTMENT OF "
            "COUNCILLOR WOOLLEY AS CHAIR\nOF THE GOVERNANCE COMMITTEE\nCouncillors Ashdown, Belsey and Boone.\n"
            "FOR THE APPOINTMENT OF COUNCILLOR FIELD AS CHAIR\nOF THE GOVERNANCE COMMITTEE\nCouncillors Bennett, "
            "Diplock and Field.\nABSTENTIONS\nCouncillor Shing.\n14.22\nThe votes being equal, the Chairman exercised "
            "his casting vote in\nfavour of Councillor Woolley.\n")
    refused: list[str] = []
    assert votes.parse(text, members("Ashdown", "Belsey", "Boone", "Bennett", "Diplock", "Field", "Shing",
                                     "Woolley"), refused=refused) == []
    assert votes.ELECTION in refused


def test_a_vote_on_one_nominee_for_and_against_is_still_read():
    # Portsmouth, the same meeting: one nomination, with members for, against and abstaining, is an ordinary vote
    text = ("The following members voted in favour:\nCouncillor Yinka Adeniran\nCouncillor Matthew Atkins\n"
            "The following members voted against:\nCouncillor Dave Ashmore\nThe following member abstained from "
            "voting:\nCouncillor Chris Attwell\nIt was therefore RESOLVED that Councillor Lee Mason be appointed.")
    found = votes.parse(text, members("Yinka Adeniran", "Matthew Atkins", "Dave Ashmore", "Chris Attwell"))
    assert sides(found) == {"for": ["Yinka Adeniran", "Matthew Atkins"], "against": ["Dave Ashmore"],
                            "abstain": ["Chris Attwell"]}


# 3. Fareham: a list in brackets, a side given after it, and the result before it

def test_a_bracketed_list_with_each_side_given_after_its_names_fareham():
    # E07000087:3847:17914 (26 February 2021): the list was read as one name, matched to one member
    text = ("On the recommendations being put\nto the meeting, they were declared CARRIED with 3 voting in favour, 2 "
            "voting\nagainst and 1 abstaining.\n(Councillors K A Barton, I J\nBastable and S D T Woodward voting in "
            "favour,\nCouncillors J M Englefield and L Keeble voting against and Councillor Mrs C\nHeneghan "
            "abstaining).\nRESOLVED that the Council:\n(1) notes\nthat on 26 February 2021 the Council calculated the "
            "Council Tax Base 2021/22\n(3) notes that the following amounts be calculated by the\nCouncil for the "
            "year 2021/22 in accordance with Sections 31 to 36 of the Act:\n")
    found = votes.parse(text, members("Keith Barton", "Ian Bastable", "Sean Woodward", "Jim Englefield",
                                      "Leslie Keeble", "Carol Heneghan"))
    assert sides(found) == {"for": ["Keith Barton", "Ian Bastable", "Sean Woodward"],
                            "against": ["Jim Englefield", "Leslie Keeble"], "abstain": ["Carol Heneghan"]}
    assert {v.outcome for v in found} == {"carried"}


def test_a_side_given_after_its_names_is_not_a_heading_far_before_it_fareham():
    # E07000087:3950:20059: "against the funding sources available and he outlined a number of these:" was taken
    # for the vote's side against, and the list against was left out
    text = ("he outlined the balance of spend against the funding sources available and he outlined a number of "
            "these: " + "The spending review was delayed again. " * 8 + "On being put to the meeting, the "
            "recommendations were declared CARRIED with 2 voting in favour and 1\nvoting against.\n(Councillors\n"
            "I Bastable and S D T\nWoodward voting in favour and Councillor J M Englefield voting against).\n"
            "RESOLVED that the recommendations\nof the Executive be accepted")
    found = votes.parse(text, members("Ian Bastable", "Sean Woodward", "Jim Englefield"))
    assert sides(found) == {"for": ["Ian Bastable", "Sean Woodward"], "against": ["Jim Englefield"]}
    assert "funding sources" not in found[0].excerpt


# 4. One member twice on one side of a table

def test_a_table_vote_with_one_member_twice_on_one_side_is_refused_guildford():
    # E07000209:1264:10456:1: names split across a table's cells, matched to one member three times
    excerpt = "Councillor | For | Against | Abstain … (4 members)"
    block = [Vote(0, "for", "Angela Goodwin", "1", "", "", excerpt),
             Vote(0, "abstain", "Diana", "146", "", "", excerpt),
             Vote(0, "abstain", "Jones", "146", "", "", excerpt),
             Vote(0, "abstain", "Diana Jones", "146", "", "", excerpt)]
    assert votes.refusal(block) == "one member twice on one side"


def test_a_repeated_heading_row_in_a_table_is_no_name_test_valley():
    # E07000093:2944:5303:0: "For", "Against" and "Abstained", the heading again after a page break, were names
    table = [["For", "Against", "Abstained"], ["Adams King", "Baverstock", "Flood"], ["Andersen", "", ""],
             ["For", "Against", "Abstained"], ["Neal", "Lashbrook", ""]]
    found = votes.parse_tables([table], members("Adams King", "Andersen", "Neal", "Baverstock", "Lashbrook",
                                                "Flood"))
    assert sides(found) == {"for": ["Adams King", "Andersen", "Neal"], "against": ["Baverstock", "Lashbrook"],
                            "abstain": ["Flood"]}


def test_initials_alone_are_no_name_broxtowe():
    # E07000172:3978:13889: "A W G A Stockwell" (one councillor) was read as "A W", "G A" and "Stockwell"
    assert votes.split_names("A W G A Stockwell") == ["A W G A Stockwell"]
    assert votes.Matcher(members("Councillor Adam W G A Stockwell")).match("A W G A Stockwell") == \
        "Councillor Adam W G A Stockwell"
    # names run together in columns are still split
    assert votes.split_names("Bagshaw Mann P Innes Mannion-Brunt") == ["Bagshaw", "Mann", "P Innes", "Mannion-Brunt"]


# 5. The vote's own result, never another question's

def test_the_amendments_result_before_a_vote_on_the_substantive_motion_is_not_its_result():
    # Bracknell Forest (E06000036:10411:99912:0): "lost", the amendment's, was shown for the motion
    text = ("On being put to the vote the amendment fell. A recorded vote was taken on the substantive motion and the "
            "voting was as follows: FOR (3): Councillors Allen, Angell and Atkinson ABSTAIN (2): Councillor Bidwell "
            "and Brown Therefore it was RECOMMENDED TO COUNCIL on 24 February 2022 that: 2.1 Capital Programme")
    found = votes.parse(text, members("Allen", "Angell", "Atkinson", "Bidwell", "Brown"))
    assert sides(found) == {"for": ["Allen", "Angell", "Atkinson"], "abstain": ["Bidwell", "Brown"]}
    assert {v.outcome for v in found} == {""}


def test_an_amendment_carried_that_formed_the_substantive_motion_is_its_own_vote():
    # Worcestershire (E10000034:7893:30764:1): the result and the vote are the amendment's
    text = ("At the conclusion of the debate and on a named vote this amendment was carried and formed part of the "
            "substantive motion. Those in favour of the amendment were: Mr A Fry, Ms P A Hill and Mr M E Jenkins. "
            "(3) Those against the amendment were: Mr A A J Adams and Mr R C Adams. (2) An amendment was then moved")
    found = votes.parse(text, members("Andy Fry", "Pattie Hill", "Matt Jenkins", "Alastair Adams", "Rob Adams"))
    assert sides(found) == {"for": ["Andy Fry", "Pattie Hill", "Matt Jenkins"],
                            "against": ["Alastair Adams", "Rob Adams"]}
    assert {v.outcome for v in found} == {"carried"}


def test_a_resolution_that_gives_the_result_in_its_first_words():
    # Nuneaton and Bedworth (E07000219:1-20190911:minutes:1)
    text = ("A recorded vote was taken on the motion as follows: For: Councillors, J.B Beaumont, K. Brindley-Edwards; "
            "D. Brown and S. Croft. Against: None Abstentions: None RESOLVED that the motion was carried. b) Bedworth "
            "Civic Hall")
    found = votes.parse(text, members("John Beaumont", "Kristofer Brindley-Edwards", "Dave Brown", "Sue Croft"))
    assert len(sides(found)["for"]) == 4
    assert {v.outcome for v in found} == {"carried"}


def test_a_result_is_said_of_the_nearest_question_renfrewshire():
    # S12000038:5355:13:0: "... 5 members having voted for the first amendment and 13 members having abstained, the
    # motion was declared carried" was read as the amendment's
    text = ("On the roll being called, between the motion and the first amendment, the following members voted for "
            "the first amendment: Councillors N Graham and Gray.\nThe following members voted for the motion: "
            "Councillors Adam, Burns and Steel.\nThe following members abstained: Councillors Clark.\n3 members "
            "having voted for the motion, 2 members having voted for the first amendment and 1 member having "
            "abstained, the motion was declared carried.\n")
    found = votes.parse(text, members("N Graham", "Gray", "Adam", "Burns", "Steel", "Clark"))
    assert sides(found) == {"against": ["N Graham", "Gray"], "for": ["Adam", "Burns", "Steel"],
                            "abstain": ["Clark"]}
    assert {v.outcome for v in found} == {"motion carried"}
    assert shown(found) == "motion carried"


def test_neither_the_motion_nor_the_amendment_carried_renfrewshire():
    # S12000038:6537:7:0: shown as "motion carried", where both fell for want of a two-thirds majority
    text = ("On the roll being called, the following members voted for the amendment: Councillors Ann-Dowling, Clark "
            "and Smith.\nThe following members voted for the motion: Councillors Adam, Shaw, Steel and Paterson.\n"
            "3 members having voted for the amendment and 4 members having voted for the motion, neither the motion "
            "nor amendment received the required two-thirds majority and both fell.\n")
    found = votes.parse(text, members("Ann-Dowling", "Clark", "Smith", "Adam", "Shaw", "Steel", "Paterson"))
    assert len(found) == 7
    assert {v.outcome for v in found} == {""}


# 6. Matching: letters after a name, a lost space, a hyphenated first name; never a surname alone against a first name

def test_letters_after_a_name_and_a_lost_space_still_match():
    m = votes.Matcher(members("Councillor Stephen Sowerby", "Councillor Melvin Cohen", "Councillor Dean Cohen",
                              "Councillor Thavathuray Jeyaranjan", "Councillor Kath Morrill-Ashford",
                              "Councillor Mary Ann McKillop", "Councillor Sean McKillop"))
    assert m.match("Stephen Sowerby MA") == "Councillor Stephen Sowerby"            # Barnet
    assert m.match("Melvin Cohen LLB") == "Councillor Melvin Cohen"
    assert m.match("Dean Cohen BSc (Hons)") == "Councillor Dean Cohen"
    assert votes.split_names("CouncillorThavathuray Jeyaranjan") == ["Thavathuray Jeyaranjan"]   # Redbridge
    assert m.match("Thavathuray Jeyaranjan") == "Councillor Thavathuray Jeyaranjan"
    assert m.match("Katherine-Ann Morrill-Ashford") == "Councillor Kath Morrill-Ashford"        # Wigan
    # "MA" is initials before or after a surname, never a degree taken from it (decision 68)
    assert m.match("McKillop MA") == "Councillor Mary Ann McKillop"
    assert m.match("MA McKillop") == "Councillor Mary Ann McKillop"
    # and a first name that conflicts is never matched on the surname (K3)
    assert m.match("Mark Cohen") == ""
    assert m.match("Stephen Cohen MA") == ""


# 7. Names lost or read where there were none

def test_a_role_after_a_name_is_the_same_member_portsmouth():
    # E06000044:5327:24099: "Councillor Jason\nFazackarley, Lord Mayor" was two abstainers
    text = ("The following members voted in favour:\nCouncillor Richard\nAdair\nCouncillor\nBenedict Swann\n"
            "No members voted against.\nThe following member abstained from voting:\nCouncillor Jason\n"
            "Fazackarley, Lord Mayor\nIt was therefore RESOLVED that the motion in the name of\nCouncillor Spencer "
            "Gardner was declared\nCARRIED.\n")
    found = votes.parse(text, members("Richard Adair", "Benedict Swann", "Jason Fazackarley"))
    # ... and the last name before "No members voted against" is kept (E06000044:5848:27074:0 lost Swann)
    assert sides(found) == {"for": ["Richard Adair", "Benedict Swann"], "abstain": ["Jason Fazackarley"]}
    assert {v.outcome for v in found} == {"carried"}
    # "the Mayor" in a list is the mayor besides the others
    assert votes.split_names("Councillors Smith, Jones, the Mayor and Brown") == ["Smith", "Jones", "the Mayor",
                                                                                 "Brown"]


def test_a_list_ends_at_a_bracket_of_prose_and_at_interests_declared_manchester():
    # E08000003:5335:19919:0 and 19920:0: Power and Steven were left out
    text = ("Voting for\nCouncillors:\nAhmed Ali, Akbar and Zafar\nVoting against\n-\nAbstaining from the\nvote\n"
            "Councillors:\nAstley, Fisher, McCullough and\nPower\n(During the debate on the motion the Lord\nMayor "
            "adjourned the meeting for five minutes. The meeting resumed\nat 12.12pm.)")
    found = votes.parse(text, members("Ahmed Ali", "Akbar", "Zafar", "Astley", "Fisher", "McCullough", "Power"))
    assert sides(found)["abstain"] == ["Astley", "Fisher", "McCullough", "Power"]
    text = ("Voting for\nCouncillors:\nAhmed Ali, Akbar and Zafar\nVoting against\n-\nAbstaining from the\nvote\n"
            "Councillors:\nAsanga-Rae, Nunney and Steven\nInterests were\ndeclared by the following Councillors:\n"
            "Ahmed Ali, Amin,\nAsanga-Rae")
    found = votes.parse(text, members("Ahmed Ali", "Akbar", "Zafar", "Asanga-Rae", "Nunney", "Steven", "Amin"))
    assert sides(found)["abstain"] == ["Asanga-Rae", "Nunney", "Steven"]


def test_a_list_ends_at_members_having_voted_renfrewshire():
    # S12000038:4122:6:0: "The following member abstained: Councillor McCartin\n19 members having voted ..."
    text = ("On the roll being called, the following members voted for the amendment: Councillors Adam-McGregor, "
            "Burns and Steel.\nThe following members voted for the motion: Councillors Begg, Bibby, Binks and "
            "Strang.\nThe following member abstained: Councillor McCartin\n3 members having voted for the amendment, "
            "4 members having voted for the\nmotion and one member having abstained, the motion was accordingly "
            "declared carried.\nDECIDED:\n(a) That the completion be noted;")
    found = votes.parse(text, members("Adam-McGregor", "Burns", "Steel", "Begg", "Bibby", "Binks", "Strang",
                                      "McCartin"))
    assert sides(found)["abstain"] == ["McCartin"]


def test_those_abstaining_were_and_a_title_worcestershire():
    # E10000034:3152:9645:1: "Those abstaining were Prof J W\nRaine (1)" was not read
    text = ("Those in favour of the motion\nwere: Ms P Agar, Mr P Denham and Mr A Fry. (3)\nThose against the motion "
            "were:\nMr A A J Adams, Mr R C Adams. (2)\nThose abstaining were Prof J W\nRaine (1)\nAn amendment was "
            "then moved by\nMrs E B Tucker")
    found = votes.parse(text, members("Pat Agar", "Paul Denham", "Andy Fry", "Alastair Adams", "Rob Adams",
                                      "John Raine"))
    assert sides(found)["abstain"] == ["John Raine"]


def test_words_after_a_list_starting_as_are_no_name_causeway_coast():
    # N09000004:1-20210504:minutes:0: "Nicholl, Peacock \n\n As Chair of Leisure and Development Committee" gave an
    # abstainer "Development Committee" and lost Peacock, with the count of 9 still right
    text = ("26 Members voted For; 0 Members voted Against; 3 Members Abstained. \n The Mayor declared the Proposal "
            "Carried.  \n\nFor (2)  \n\nAldermen Baird, Boyle \n\nAbstain (3) \n\nCouncillors Bateson, Nicholl, "
            "Peacock \n\n  As Chair of Leisure and Development Committee, Councillor Nicholl wished to   \n  have "
            "recorded that he did not agree")
    found = votes.parse(text, members("Baird", "Boyle", "Bateson", "Nicholl", "Peacock"))
    assert sides(found)["abstain"] == ["Bateson", "Nicholl", "Peacock"]


# 8. A layout that can't be read safely is left out, and counted

def test_sides_given_after_their_names_and_a_dash_are_left_out_denbighshire():
    # W06000004:5819:14999:0 and :1: Mainon, who voted against, was shown voting for
    text = ("The votes for each of the above recommendations were recorded as follows – (a) Councillors Hugh Evans, "
            "Bobby Feeley and Mark Young – IN FAVOUR Councillor Richard Mainon – AGAINST Councillors Huw "
            "Hilditch-Roberts and Tony Thomas – ABSTAINED (b) Councillors Hugh Evans and Mark Young – IN FAVOUR "
            "Councillor Richard Mainon – AGAINST Councillors Brian Jones and Tony Thomas – ABSTAINED")
    refused: list[str] = []
    assert votes.parse(text, members("Hugh Evans", "Bobby Feeley", "Mark Young", "Richard Mainon",
                                     "Huw Hilditch-Roberts", "Tony Thomas", "Brian Jones"), refused=refused) == []
    assert refused == ["each side given after its names, after a dash, which is not read"]


# 9. Words in a motion's text read as a side (Renfrewshire's budget and appointments, South Ribble)

def test_for_the_following_in_a_motions_text_is_no_side_renfrewshire():
    # S12000038:5961:11:0 showed "Schools Advice Support" voting for, alone, against the amendment's 11
    text = ("Council agrees to provide support of £0.545 million for 2026/27 for the following related initiatives: "
            "• £0.095 million to continue funding the Welfare Rights Advocacy service and Schools Advice Support. "
            + "The budget is set out in the appendix. " * 8 +
            "On the roll being called, the following members voted for the amendment: Councillors Clark, Davidson "
            "and Smith. The following members voted for the motion: Councillors Adam, Burns, Hughes and Steel. 3 "
            "members having voted for the amendment and 4 members having voted for the motion, the motion was "
            "accordingly declared carried.")
    found = votes.parse(text, members("Clark", "Davidson", "Smith", "Adam", "Burns", "Hughes", "Steel"))
    assert sides(found) == {"against": ["Clark", "Davidson", "Smith"], "for": ["Adam", "Burns", "Hughes", "Steel"]}


def test_drawn_for_the_panel_as_undernoted_is_no_side_renfrewshire():
    # S12000038:4484:14:0 showed "Bursaries" and "Personnel Appeals" voting for, and lost the motion's 23
    text = ("(ix) Appeals – from the pool of all 43 members, members to be drawn for the Appeals Panel as "
            "undernoted:- Bursaries and Endowments Appeals Panel – 4 members; Personnel Appeals Panel – 3 members. "
            + "Each panel meets as required. " * 12 +
            "On the roll being called, the following members voted for the amendment: Councillors Clark, Davidson "
            "and Smith. The following members voted for the motion: Councillors Adam, Burns, Hughes and Steel. 3 "
            "members having voted for the amendment and 4 members having voted for the motion, the motion was "
            "accordingly declared carried.")
    found = votes.parse(text, members("Clark", "Davidson", "Smith", "Adam", "Burns", "Hughes", "Steel"))
    assert sides(found) == {"against": ["Clark", "Davidson", "Smith"], "for": ["Adam", "Burns", "Hughes", "Steel"]}


def test_a_sentence_starting_that_is_no_name_renfrewshire():
    # S12000038:5355:13:0 showed "That the United Kingdom" abstaining, from the motion's text, and lost the 13
    text = ("That a majority of UN member states voted in favour of officially recognising statehood. That the United "
            "Kingdom abstained on this vote. " + "The motion's text continues. " * 25 +
            "On the roll being called between the motion and the first amendment, the following members voted for "
            "the first amendment: Councillors Gray and Leishman. The following members voted for the motion: "
            "Councillors Adam, Burns and Steel. The following members abstained: Councillors Clark and Smith. 2 "
            "members having voted for the first amendment, 3 members having voted for the motion and 2 members "
            "having abstained, the motion was declared carried.")
    found = votes.parse(text, members("Gray", "Leishman", "Adam", "Burns", "Steel", "Clark", "Smith"))
    assert sides(found) == {"against": ["Gray", "Leishman"], "for": ["Adam", "Burns", "Steel"],
                            "abstain": ["Clark", "Smith"]}


def test_counts_in_brackets_before_the_lists_are_no_list_south_ribble():
    # E07000126:4227:25056:0: "(Against: 27, For: 17) That the amendment be lost." before the lists
    text = ("A vote was subsequently taken on the amendment and, Resolved: (Against: 3, For: 2) That the amendment be "
            "lost. For: Councillors Damian Bretherton and Joan Burrows. Against: Councillors Jacky Alty, Hilary "
            "Bedford and Jane Bell. It was proposed by the Leader of the Council")
    found = votes.parse(text, members("Damian Bretherton", "Joan Burrows", "Jacky Alty", "Hilary Bedford",
                                      "Jane Bell"))
    assert sides(found) == {"for": ["Damian Bretherton", "Joan Burrows"],
                            "against": ["Jacky Alty", "Hilary Bedford", "Jane Bell"]}


def test_a_double_barrelled_name_with_a_spaced_dash_is_one_name_nuneaton():
    # E07000219:1-20221214:minutes:0 left out "R. Baxter – Payne" (23 against where the minutes name 24), and
    # "R. Baxter- Payne" was left unmatched; never a role after a name ("Smith – Chair")
    text = ("A recorded vote was taken on the amendment as follows: FOR: Councillors K. Kondakor and M. Wright AGAINST: "
            "Councillors R. Baxter – Payne, B. Beetham and S. Coates- Jarman ABSENTIONS: J. Sheppard and E. Shiers. "
            "The amendment was lost.")
    found = votes.parse(text, members("K. Kondakor", "M. Wright", "Richard Baxter-Payne", "B. Beetham",
                                      "Shane Coates-Jarman", "J. Sheppard", "E. Shiers"))
    assert sides(found)["against"] == ["Richard Baxter-Payne", "B. Beetham", "Shane Coates-Jarman"]
    assert "Smith-Chair" not in votes.split_names("Councillors Smith – Chair, Jones")


def test_a_list_runs_on_past_in_the_chair_rotherham():
    # E08000007:27096:63796:0 showed one name, "The Mayor ( Dean Fitzpatrick) in", for the budget: the list stopped
    # at "the chair"
    text = ("The names of those councillors voting on this resolution were recorded as follows:- Those councillors who "
            "voted for the resolution were:- The Mayor (Councillor Dean Fitzpatrick) in the chair; Deputy Mayor "
            "(Councillor Chris Gordon); Councillors Malcolm Allan, Lou Ankers and Paul Ankers. Those councillors who "
            "voted against the resolution were:- Councillors Brian Bagnall and Sheila Bailey.")
    found = votes.parse(text, members("Dean Fitzpatrick", "Chris Gordon", "Malcolm Allan", "Lou Ankers", "Paul Ankers",
                                      "Brian Bagnall", "Sheila Bailey"))
    assert sides(found) == {"for": ["Dean Fitzpatrick", "Chris Gordon", "Malcolm Allan", "Lou Ankers", "Paul Ankers"],
                            "against": ["Brian Bagnall", "Sheila Bailey"]}


def test_a_list_runs_on_past_the_chairman_and_bracketed_initials_teignbridge():
    # E07000045:463:2392:0 showed 15 for and 6 against, where the minutes name 23 and 14: the list stopped at
    # "the Chairman," and at "(G) Hook", read as a new paragraph "(b)"; "The Chair, Councillor ..." still ends a list
    text = ("the recorded vote was as follows:- Voting for:- Councillors Austen, Barker, the Chairman, Lake and Winsor. "
            "(5 Members) Voting against:- Councillors Connett, Hayes, (G) Hook, (J) Hook and Keeling. (5 Members) "
            "Absent:- Councillor Orme.")
    found = votes.parse(text, members("Austen", "Barker", "Lake", "Winsor", "Connett", "Hayes", "Keeling"))
    assert [v.name for v in found if v.side == "for"] == ["Austen", "Barker", "the Chairman", "Lake", "Winsor"]
    assert [v.name for v in found if v.side == "against"] == ["Connett", "Hayes", "(G) Hook", "(J) Hook", "Keeling"]
    text = ("For Councillors Bateson, Bell and Clarke (3) Against Councillors Ashton and Wilson (2) The Chair, "
            "Councillor McPeake declared the motion carried.")
    found = votes.parse(text, members("Bateson", "Bell", "Clarke", "Ashton", "Wilson", "McPeake"))
    assert sides(found) == {"for": ["Bateson", "Bell", "Clarke"], "against": ["Ashton", "Wilson"]}


def test_a_list_ends_at_total_for_north_hertfordshire():
    # E07000099:2390:10138:0: "... Richard Thake and Tom Tyson. Total For: 39 Total Against: Nil ... resolutions (2),
    # (3), (4) and (5)": the list must end at the total, not take "(4)" for its count
    text = ("The recorded vote regarding Resolution (1) was as follows: For: Councillors: Ian Albert, Daniel Allen and "
            "Tom Tyson. Total For: 3 Total Against: Nil Total Abstain: Nil The recorded vote regarding resolutions (2), "
            "(3), (4) and (5) was as follows:")
    refused: list[str] = []
    found = votes.parse(text, members("Ian Albert", "Daniel Allen", "Tom Tyson"), refused=refused)
    assert sides(found) == {"for": ["Ian Albert", "Daniel Allen", "Tom Tyson"]} and refused == []
