"""Named votes read wrongly on the live site in December 2026, and the guard that now refuses a vote whose names don't
add up (the research plan of 8 December 2026, K2 to K4; docs/DECISIONS.md, 68). Each text is the minutes' own words,
from the extract the site showed; where a list is shortened, its printed counts are shortened with it."""

from collections import Counter

from councils.parse import votes
from councils.parse.votes import Member


def members(*names: str) -> list[Member]:
    return [Member(n, n, "Committee Member") for n in names]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id or v.name)
    return out


def blocks(found) -> dict[int, list]:
    out: dict[int, list] = {}
    for v in found:
        out.setdefault(v.block, []).append(v)
    return out


def test_members_voted_in_favour_runs_into_councillor_portsmouth():
    # Portsmouth, E06000044:4635:18593:0: every name was shown as abstaining, "voted in favour Councillor ..." having
    # been read as a side given after the names before it
    text = ("At the conclusion of the debate, eight members of the council requested that a recorded vote be taken on "
            "this item under Standing Order No.48b. The following members voted in favour Councillor Matthew Atkins "
            "Councillor Simon Bosher Councillor Hannah Brent Councillor Ryan Brent, Councillor Lewis Gosling, "
            "The following members voted against Councillor Dave Ashmore, Councillor Kimberly Barrett, Councillor Tom "
            "Coles, The following member abstained from voting Councillor Frank Jonas The motion was declared LOST.")
    ms = members("Matthew Atkins", "Simon Bosher", "Hannah Brent", "Ryan Brent", "Lewis Gosling", "Dave Ashmore",
                 "Kimberly Barrett", "Tom Coles", "Frank Jonas")
    found = votes.parse(text, ms)
    assert sides(found) == {
        "for": ["Matthew Atkins", "Simon Bosher", "Hannah Brent", "Ryan Brent", "Lewis Gosling"],
        "against": ["Dave Ashmore", "Kimberly Barrett", "Tom Coles"],
        "abstain": ["Frank Jonas"],
    }
    assert votes.refusal(found) is None


def test_hannah_brent_is_not_ryan_brent():
    # K3: a first name written out decides; a member who only shares the surname is someone else
    m = votes.Matcher(members("Ryan Brent", "Philip Cohen"))
    assert m.match("Hannah Brent") == ""
    assert m.match("Ryan Brent") == "Ryan Brent"
    assert m.match("Dean Cohen") == ""
    assert m.match("P Cohen") == "Philip Cohen"


def test_initials_after_the_surname_causeway():
    # "McKillop MA" (Causeway Coast and Glens): the member's initials, not a degree
    m = votes.Matcher(members("Margaret Anne McKillop", "Sharon McKillop"))
    assert m.match("McKillop MA") == "Margaret Anne McKillop"
    assert m.match("McKillop S") == "Sharon McKillop"


def test_initials_decide_between_members_who_share_a_surname():
    m = votes.Matcher(members("Elaine Mary Giles", "Elizabeth Ann Giles", "Sophia Choudhary",
                              "Mohammed Shahid Choudhary"))
    assert m.match("E M Giles") == "Elaine Mary Giles"
    assert m.match("E A Giles") == "Elizabeth Ann Giles"
    assert m.match("E Giles") == ""                       # either of them: left unmatched
    assert m.match("M.S. Choudhary") == "Mohammed Shahid Choudhary"
    assert m.match("Sophia Choudhary") == "Sophia Choudhary"


def test_dash_for_a_side_is_none_manchester():
    # Manchester, 19920:0: "Voting against -" with no names, then the abstainers; every name was put against
    text = ("Named vote: For the motion: Councillors: Abdullatif, Alam, Azra Ali, Ahmed Ali, Amin, Wright and Zafar "
            "Voting against - Abstaining from the vote Councillors: Asanga-Rae, Nunney and Steven Interests were "
            "declared by")
    ms = members("Abdullatif", "Alam", "Azra Ali", "Ahmed Ali", "Amin", "Wright", "Zafar", "Asanga-Rae", "Nunney",
                 "Steven")
    found = votes.parse(text, ms)
    got = sides(found)
    assert got["for"] == ["Abdullatif", "Alam", "Azra Ali", "Ahmed Ali", "Amin", "Wright", "Zafar"]
    assert "against" not in got
    assert got["abstain"][:2] == ["Asanga-Rae", "Nunney"]


def test_who_spoke_is_no_vote_durham():
    # Durham, 73842:0: those who spoke for and against the amendment were shown as its votes
    text = ("Councillors J Quinn, J Cook, K Genner and D Grimes spoke in favour of the Amendment. Councillors "
            "P Molloy, A Hopgood, C Martin and M Wilkes spoke against the Amendment. Councillor C Hunt requested a "
            "named vote that was supported. Upon taking a vote on the Amendment: For Councillors J Quinn, J Cook and "
            "K Genner. Against Councillors P Molloy, A Hopgood and C Martin. Abstain Councillor R Burriss. The "
            "Amendment became the Substantive Motion.")
    ms = members("John Quinn", "Jake Cook", "Kevin Genner", "David Grimes", "Paul Molloy", "Amanda Hopgood",
                 "Carl Martin", "Mark Wilkes", "Robert Burriss")
    found = votes.parse(text, ms)
    assert sides(found) == {"for": ["John Quinn", "Jake Cook", "Kevin Genner"],
                            "against": ["Paul Molloy", "Amanda Hopgood", "Carl Martin"],
                            "abstain": ["Robert Burriss"]}


def test_amendment_first_renfrewshire():
    # Renfrewshire, 5961:11: the amendment's supporters listed first were shown as voting for the motion
    text = ("On the roll being called, the following members voted for the amendment: Councillors Ann-Dowling, Clark "
            "and Davidson. The following members voted for the motion: Councillors Adam, Airlie-Nicolson, Burns and "
            "Steel. The following members abstained: Councillors Devine and Hood. 3 members having voted for the "
            "amendment, 4 members having voted for the motion and 2 members having abstained, the motion was "
            "accordingly declared carried.")
    ms = members("Ann-Dowling", "Clark", "Davidson", "Adam", "Airlie-Nicolson", "Burns", "Steel", "Devine", "Hood")
    found = votes.parse(text, ms)
    assert sides(found) == {"against": ["Ann-Dowling", "Clark", "Davidson"],
                            "for": ["Adam", "Airlie-Nicolson", "Burns", "Steel"], "abstain": ["Devine", "Hood"]}
    assert votes.refusal(found) is None


def test_declining_to_vote_dundee():
    # Dundee, 5 March 2026: the count closing a list, and the members "declining to vote" after it
    text = ("On a division, there voted for the motion - Bailie Sawers, Lord Provost Campbell and Councillors "
            "Anderson, Black and Tolland (5); and for the amendment - Bailies Macpherson and Scott and Councillors "
            "Coleman and Crichton (4) - Bailies Keenan and Wright and Councillors Cruickshank and Finnegan declining "
            "to vote - whereupon the motion was declared carried.")
    ms = [Member("sawers", "Bailie Sawers", "Committee Member"), Member("campbell", "Lord Provost Campbell", "Provost"),
          *members("Anderson", "Black", "Tolland", "Macpherson", "Scott", "Coleman", "Crichton", "Keenan", "Wright",
                   "Cruickshank", "Finnegan")]
    found = votes.parse(text, ms)
    got = Counter(v.side for v in found)
    assert got == {"for": 5, "against": 4, "abstain": 4}
    assert votes.refusal(found) is None


def test_count_after_a_dash_east_lindsey():
    # East Lindsey: "... Simpson and Watson – 37": the last name was lost with the count
    text = ("For the Proposals: Councillors Aldridge, Arnold, Simpson and Watson – 4 Against the Proposals: None "
            "Abstentions: Councillor Makinson-Sanders - 1 Absent: Councillors Avison and Bowkett")
    ms = members("Aldridge", "Arnold", "Simpson", "Watson", "Makinson-Sanders", "Avison", "Bowkett")
    found = votes.parse(text, ms)
    assert sides(found) == {"for": ["Aldridge", "Arnold", "Simpson", "Watson"], "abstain": ["Makinson-Sanders"]}


def test_capital_headings_east_sussex():
    # East Sussex: "ABSTENTIONS Councillors ..." in capitals, with no colon, was not read
    text = ("A recorded vote was taken on the motion moved by Councillor Tutt. The motion was CARRIED with the votes "
            "being cast as follows: FOR THE MOTION Councillors Azad, Beaver and Tutt. AGAINST THE MOTION Councillors "
            "Daniel and Fisher. ABSTENTIONS Councillors Cross and Collier.")
    ms = members("Azad", "Beaver", "Tutt", "Daniel", "Fisher", "Cross", "Collier")
    found = votes.parse(text, ms)
    assert sides(found) == {"for": ["Azad", "Beaver", "Tutt"], "against": ["Daniel", "Fisher"],
                            "abstain": ["Cross", "Collier"]}


def test_absent_did_not_vote_is_no_name_plymouth():
    text = ("For (2) Councillors Allen and Allison. Against: (0) Abstain: (0) Absent/Did not vote: (1) Councillor "
            "Sproston.")
    found = votes.parse(text, members("Allen", "Allison", "Sproston"))
    assert sides(found) == {"for": ["Allen", "Allison"]}


def test_not_in_favour_is_against_newham():
    text = ("Those Members in Favour of the Recommendations (2) Councillors Areeq Chowdhury and Zuber Gulamussen "
            "Members Not in Favour of the Recommendations (1) Councillors Caroline Adaja. The recommendations were "
            "agreed.")
    found = votes.parse(text, members("Areeq Chowdhury", "Zuber Gulamussen", "Caroline Adaja"))
    assert sides(found) == {"for": ["Areeq Chowdhury", "Zuber Gulamussen"], "against": ["Caroline Adaja"]}


def test_totals_and_what_was_recorded_are_no_headings_gosport():
    text = ("In accordance with Standing Order 10.8 the names of Members voting for and against recommendation (iv) "
            "were recorded as follows: In favour: Councillors H Akberali and T Aziz. Total in favour: 2 Against: "
            "Councillors J Brown. Total against: 1 Present not voting: The Mayor.")
    found = votes.parse(text, members("Hana Akberali", "Tariq Aziz", "John Brown"))
    assert sides(found) == {"for": ["Hana Akberali", "Tariq Aziz"], "against": ["John Brown"]}
    assert votes.refusal(found) is None


def test_reason_for_the_decision_is_no_side_dartford():
    text = ("Record of the voting: For (3): Councillors Baldock, Castle and Sole Against: None Abstained: None Reason "
            "for the decision: This allows for further input from residents and stakeholders.")
    found = votes.parse(text, members("Alan Baldock", "Lee Castle", "Mike Sole"))
    assert sides(found) == {"for": ["Alan Baldock", "Lee Castle", "Mike Sole"]}


# ---------- the guard


def test_printed_count_differs_from_names_croydon():
    # Croydon: "FOR: (24)" over 25 names; a misprint or a name taken from elsewhere, never shown
    text = ("the amended substantive motion was put to the vote and the result was as follows: FOR: (2) Councillors "
            "S. Adams, S. Ahmed, J. Athwal. AGAINST: (0) ABSTAIN: (1) Councillor Roy Emmett (Mayor) Resolved: That")
    ms = members("Stella Adams", "Sabina Ahmed", "Jason Athwal", "Roy Emmett")
    found = votes.parse(text, ms)
    assert votes.refusal(found) == "the minutes print “FOR: (2)”, and 3 names were read for for"


def test_a_count_in_a_sentence_must_agree_north_yorkshire():
    head = ("The vote was taken by roll call on the motion, and declared defeated with 2 for, 3 against, and one "
            "abstention. For: Councillors Chris Aldred and Joy Andrews. Against: Councillors Karl Arthur, Alyson "
            "Baker and Derek Bastiman.")
    ms = members("Chris Aldred", "Joy Andrews", "Karl Arthur", "Alyson Baker", "Derek Bastiman", "Ann Other")
    assert votes.refusal(votes.parse(head + " Abstentions: Councillor Ann Other.", ms)) is None
    found = votes.parse(head + " Members then moved to the next item.", ms)
    assert votes.refusal(found) == "the minutes print “one abstention”, and 0 names were read for abstain"


def test_list_count_needs_a_name_before_it_aberdeen():
    # "Declined to vote (1)" after the amendment's list is not that list's count
    text = ("On a division, there voted:- For the motion (2) - Councillors Ali and Blake. For the amendment (2) - "
            "Councillors Allard and Yuill. Declined to vote (1) - Councillor Massey. Absent from the division (1) - "
            "Councillor Boulton. The Council resolved:- to adopt the motion.")
    ms = members("Ali", "Blake", "Allard", "Yuill", "Massey", "Boulton")
    found = votes.parse(text, ms)
    assert sides(found)["for"] == ["Ali", "Blake"] and sides(found)["against"] == ["Allard", "Yuill"]
    assert votes.refusal(found, scottish=True) is None


def test_a_request_by_members_is_no_count_darlington():
    text = ("In accordance with Council Procedure Rules, a request was made by five Members for a named vote on the "
            "Motion. A named vote was taken and there appeared:- For the Motion – Councillors Clarke and Durham (2) "
            "Against the Motion – Councillors Ali and Allen (2) Abstentions – Councillor Bell (1) RESOLVED - (a) That")
    found = votes.parse(text, members("Clarke", "Durham", "Ali", "Allen", "Bell"))
    assert votes.refusal(found) is None


def test_one_member_twice_on_one_side_is_refused():
    # Glasgow-style: "Scott" for Bailie Scott and for Councillor Scott, with one Scott known: neither fits better
    text = ("a roll call vote was taken as follows: For (3) Councillors Ahmed, Bailie Scott and Scott Against (1) "
            "Councillor Mace Abstain (0)")
    refused: list[str] = []
    found = votes.parse(text, members("Ali Ahmed", "Jane Scott", "Steve Mace"), refused=refused)
    assert found == []
    assert refused == ["one member twice on one side: Bailie Scott and Scott"]


def test_a_member_goes_to_the_name_that_fits_them_best():
    # Rochford: "J Newport" and "L Newport", with only Councillor L J Newport known, were both put on him (live, 2026)
    text = ("a recorded vote was taken as follows: For (3) Cllrs S Wootton, J Newport and L Newport Against (1) Cllrs "
            "S Mace Abstain (0)")
    refused: list[str] = []
    found = votes.parse(text, members("Simon Wootton", "L J Newport", "Steve Mace"), refused=refused)
    assert refused == [] and votes.refusal(found) is None
    assert {v.name: v.member_id for v in found if "Newport" in v.name} == {"J Newport": "", "L Newport": "L J Newport"}
    # Wychavon: "T Rowley" is Tony Rowley, so "Mrs A M Rowley" in the same vote is Margaret Rowley (not Tony, whose
    # long form, Anthony, starts with A); before, both went to Tony and the vote was dropped as his on two sides
    text = ("A recorded vote was taken. For (2): Councillors Mrs A M Rowley and Wootton. Against (1): Councillors "
            "T Rowley. Abstentions (0)")
    found = votes.parse(text, members("Tony Rowley", "Margaret Rowley", "Simon Wootton"))
    assert {v.name: v.member_id for v in found if "Rowley" in v.name} == {
        "Mrs A M Rowley": "Margaret Rowley", "T Rowley": "Tony Rowley"}
    # Rushmoor: "Sophia Choudhary" is Sophia, so "the Mayor (Cllr M.S. Choudhary)", who isn't listed, is nobody
    text = ("On a Recorded Vote, there voted FOR: Cllrs Sophia Choudhary and A.K. Chowdhury (2); AGAINST: Cllrs "
            "K. Dibble (1); and ABSTAINED: Cllr T.W. Mitchell and the Mayor (Cllr M.S. Choudhary) (2) and the "
            "Recommendations were DECLARED CARRIED.")
    found = votes.parse(text, members("Sophia Choudhary", "Abul Chowdhury", "Keith Dibble", "Thomas Mitchell"))
    assert {v.name: v.member_id for v in found if "Choudhary" in v.name} == {
        "Sophia Choudhary": "Sophia Choudhary", "the Mayor ( M.S. Choudhary)": ""}


def test_a_title_or_the_other_names_in_the_vote_tell_members_who_share_a_surname_apart():
    # Blackpool, E06000009:4611 and :6483: "Mrs Callow" is Maxine Callow, whom the council's record calls "Councillor
    # Mrs Maxine Callow JP", so "Callow" is Peter Callow; "Mrs Scott" is the one Scott not otherwise named. Before,
    # each of these names fitted two members or more and matched none (38 names unmatched in 38 named votes).
    text = ("Recorded vote: The voting was as follows: For the motion: Councillors Benson, Callow, Mrs Callow, "
            "D Scott, Mrs Scott and R Scott - Total 6. Against the motion: Councillor Baker - Total 1. Abstentions: "
            "None. The motion was therefore carried.")
    ms = [Member("117", "Councillor Mrs Maxine Callow JP", "Committee Member"),
          Member("120", "Councillor Peter Callow", "Committee Member"),
          Member("346", "Councillor Danny Scott", "Committee Member"),
          Member("613", "Councillor Michele Scott", "Committee Member"),
          Member("803", "Councillor Rick Scott", "Committee Member"),
          Member("b1", "Councillor Benson", "Committee Member"),
          Member("b2", "Councillor Baker", "Committee Member")]
    found = votes.parse(text, ms)
    assert {v.name: v.member_id for v in found} == {
        "Benson": "b1", "Callow": "120", "Mrs Callow": "117", "D Scott": "346", "Mrs Scott": "613",
        "R Scott": "803", "Baker": "b2"}
    assert votes.refusal(found) is None
    # a title alone is not enough where the record gives it to neither, or to both: nobody is guessed
    m = votes.Matcher([Member("1", "Councillor Peter Callow", ""), Member("2", "Councillor Maxine Callow", "")])
    assert m.match("Mrs Callow") == "" and m.match("Callow") == ""
    assert votes.Matcher([Member("1", "Councillor Mrs Ann Callow", ""), Member("2", "Councillor Mrs Maxine Callow",
                                                                               "")]).match("Mrs Callow") == ""


def test_refusal_reads_each_vote_of_an_item_on_its_own():
    # Bolsover: a later vote's names are not the earlier vote's ("For: 23 Councillors N Barker, ...")
    text = ("The amendment was put to the vote. For: 2 Councillors F Adlington-Stringer and N Baker Against: 2 "
            "Councillors J Barry and G Baxter The original Motion was put to the vote. For: 3 Councillors J Barry, "
            "G Baxter and N Baker Against: 1 Councillors F Adlington-Stringer")
    ms = members("Fran Adlington-Stringer", "Nick Baker", "Joe Barry", "Gavin Baxter")
    by = blocks(votes.parse(text, ms))
    assert len(by) == 2
    assert all(votes.refusal(b) is None for b in by.values())


# ---------- the result (K5)


def test_the_result_is_never_read_from_the_next_motion():
    vote = ("A recorded vote was taken on the amendment. For: Councillors Ali and Allen. Against: Councillors Bell, "
            "Clarke and Durham.")
    ms = members("Ali", "Allen", "Bell", "Clarke", "Durham")
    found = votes.parse(vote + " Councillor Bell then moved the substantive motion, which was carried.", ms)
    assert {v.outcome for v in found} == {""}
    assert {v.outcome for v in votes.parse(vote + " The amendment was lost.", ms)} == {"lost"}


def test_a_result_that_contradicts_the_counts_is_not_shown():
    from councils.api import titles

    assert titles.outcome({"outcome": "carried", "counts": {"for": 2, "against": 3}}) == ""
    assert titles.outcome({"outcome": "approved", "counts": {"for": 2, "against": 3}}) == ""
    assert titles.outcome({"outcome": "fell", "counts": {"for": 4, "against": 3}}) == ""
    assert titles.outcome({"outcome": "lost", "counts": {"for": 2, "against": 3}}) == "lost"


def test_a_count_before_the_names_does_not_end_the_list():
    # East Cambridgeshire, 21 February 2023: "FOR: (8) – Cllrs ..."; the count closing a list (Dundee's "Tolland (14);")
    # is only ever after a name
    text = ("a recorded vote was taken on the Amendment: FOR: (3) – Cllrs Cane, Dupré, C Whelan AGAINST: (2) – Cllrs "
            "C Ambrose Smith, D Ambrose Smith ABSTENTIONS: (0) The Amendment was declared to be lost.")
    ms = members("Charlotte Cane", "Lorna Dupré", "Christine Whelan", "Christine Ambrose Smith", "David Ambrose Smith")
    refused: list[str] = []
    found = votes.parse(text, ms, refused=refused)
    assert refused == [] and votes.refusal(found) is None
    assert Counter(v.side for v in found) == {"for": 3, "against": 2}
    assert {v.member_id for v in found if v.side == "against"} == {"Christine Ambrose Smith", "David Ambrose Smith"}
    # where the page's running footer swallowed the last name ("... Webber Agenda Item 7 - page 15 210223 Council
    # Mins ABSTENTIONS"), the names read are one short of the count, and the vote is left out
    found = votes.parse(text.replace("D Ambrose Smith", "D Ambrose Smith Agenda Item 7 - page 15 210223 Council Mins"), ms)
    assert votes.refusal(found) == "the minutes print “AGAINST: (2)”, and 1 names were read for against"
