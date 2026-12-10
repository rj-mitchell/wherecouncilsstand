"""The parser fixes found by checking the votes the K8 round left out (the research plan's K9; docs/DECISIONS.md, 76;
docs/research/unhide-check-2026-12.md), and a member whose surname is a title ("Steve Alderman", Pembrokeshire). Each
text is the minutes' own words, from the council's own document or the extract the site showed; where a list is
shortened, its printed counts are shortened with it. None of them may put a councillor on a side the minutes don't
(K2)."""

import re

from councils.parse import votes
from councils.parse.votes import Matcher, Member


def members(*names: str) -> list[Member]:
    return [Member(n, n, "Committee Member") for n in names]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id or v.name)
    return out


# 1. "for:" in a motion's text is no side's heading, unless a count comes before it

def test_for_and_a_colon_in_a_motions_text_is_no_side_stratford_on_avon():
    # E07000221:6421:46973: "... be used instead for: 2.1 Domestic Abuse Reserve" was taken for the "For" heading of
    # the first vote, and every vote of the item after it was left out
    text = ("2) The growth bid for Council Plan and Change Programme £2.2m be used instead\nfor:\n2.1\nDomestic Abuse "
            "Reserve - £50,000\n2.2\nCancellation of £2 rise in garden waste\npermits\nThereafter a recorded vote was "
            "taken individually on the Conservative Party amendments, resulting as follows:\nAmendment 1\nFor the "
            "proposal\n3 votes\n(namely, Councillors Crump, Fleming and Harvey)\nAgainst the proposal 2\nvotes\n"
            "(namely, Councillors Alcock and Adam)\nAbstentions\n1 vote\n(namely, Councillor Bromwich)\n")
    refused: list[str] = []
    found = votes.parse(text, members("Crump", "Fleming", "Harvey", "Alcock", "Adam", "Bromwich"), refused=refused)
    assert sides(found) == {"for": ["Crump", "Fleming", "Harvey"], "against": ["Alcock", "Adam"],
                            "abstain": ["Bromwich"]}
    assert refused == []


def test_a_count_in_words_before_for_and_a_colon_is_still_a_heading_hackney():
    # E09000012:4657:35963:0, as the site showed it: "three for :– Councillors Klein, Odze, and Steinberger"
    text = ("On a vote on the amendment there being: three for :– Councillors Klein, Odze, and Steinberger, two "
            "against :– Councillors Adams and Adejare Abstentions :– nil Members not present at the vote: Councillors "
            "Clark and Levy, It was; RESOLVED That the amendment be lost.")
    found = votes.parse(text, members("Klein", "Odze", "Steinberger", "Adams", "Adejare", "Clark", "Levy"))
    assert sides(found) == {"for": ["Klein", "Odze", "Steinberger"], "against": ["Adams", "Adejare"]}


# 2. A total that closes the vote before is not this vote's count

def test_the_total_of_the_vote_before_is_not_this_votes_count_north_hertfordshire():
    # E07000099:2390:10138:1: "Total For: 39", the end of the vote on resolution (1), was read as the count of the
    # vote on resolutions (2) to (5), which names 23 for, and the vote was left out
    text = ("The recorded vote regarding Resolution (1) was as follows: For: Councillors: Ian Albert, Daniel Allen, "
            "John Bishop and Tom Tyson. Total For: 4 Total Against: Nil Total Abstain: Nil The recorded vote regarding "
            "resolutions (2), (3), (4) and (5) was as follows: For: Councillors: Ian Albert, Daniel Allen and Tom "
            "Tyson. Total For: 3 Against: Councillors: John Bishop. Total Against: 1 Abstain: Councillors: David "
            "Barnard. Total Abstain: 1")
    refused: list[str] = []
    found = votes.parse(text, members("Ian Albert", "Daniel Allen", "John Bishop", "Tom Tyson", "David Barnard"),
                        refused=refused)
    second = [v for v in found if v.block == 1]
    assert sides(second) == {"for": ["Ian Albert", "Daniel Allen", "Tom Tyson"], "against": ["John Bishop"],
                             "abstain": ["David Barnard"]}
    assert refused == []


# 3. Tables with a column per side

def test_a_member_listed_again_with_their_office_counted_once_where_the_totals_say_so_york():
    # E06000014:12807:61365: "Cllr\nCullwick" and "Cllr\nCullwick (Lord Mayor)" in the column for, under totals that
    # count him once ("4 5", set with a space); the vote was left out for a member twice on one side
    table = [["For", "Against", "Abstained"], ["Cllr Aspden", "", "Cllr\nWarters"], ["Cllr\nCullwick", "", ""],
             ["Cllr Webb", "", ""], ["Cllr\nCullwick (Lord Mayor)", "", ""], ["3", "0", "1"]]
    found = votes.parse_tables([table], members("Aspden", "Cullwick", "Webb", "Warters"))
    assert sides(found) == {"for": ["Aspden", "Cullwick", "Webb"], "abstain": ["Warters"]}
    assert votes.refusal(found) is None
    # ... and where the totals count him twice, or there are none, both are kept, and the vote is left out as before
    for last in (["4", "0", "1"], ["", "", ""]):
        found = votes.parse_tables([table[:-1] + [last]], members("Aspden", "Cullwick", "Webb", "Warters"))
        assert sides(found)["for"] == ["Aspden", "Cullwick", "Webb", "Cullwick"]
        assert votes.refusal(found) == "one member twice on one side"


def test_an_initial_on_a_line_of_its_own_is_part_of_the_name_after_it_broxtowe():
    # E07000172:5333:19274: "D\nBagshaw" was read as two names, "D" and "Bagshaw"
    table = [["For", "Against", "Abstain"], ["D\nBagshaw", "", ""], ["L\nA Ball BEM", "", ""],
             ["D\nL MacRae", "", ""], ["R\nD MacRae", "", ""], ["A\nW G A Stockwell", "", ""]]
    found = votes.parse_tables([table], [Member(n, n, "Committee Member") for n in (
        "Councillor Dave Bagshaw", "Councillor Lydia Ball BEM", "Councillor Daniel MacRae",
        "Councillor Richard MacRae", "Councillor Adam W G A Stockwell")])
    assert sides(found) == {"for": ["Councillor Dave Bagshaw", "Councillor Lydia Ball BEM",
                                    "Councillor Daniel MacRae", "Councillor Richard MacRae",
                                    "Councillor Adam W G A Stockwell"]}


def test_a_cell_with_councillor_before_each_name_broken_over_lines_guildford():
    # E07000209:1264:10456: "Councillor Ramsey\nNagaty", "Councillor\nGuida Esteves" and "The Mayor,\nCouncillor\n
    # Marsha\nMoseley" were split at each line, and the votes left out or garbled
    table = [["FOR:", "AGAINST:", "ABSTAIN:"],
             ["Councillor Tim Anderson\nCouncillor Ramsey\nNagaty\nThe Deputy\nMayor,\nCouncillor Dennis\nBooth\n"
              "Councillor James\nWalsh Councillor Fiona White",
              "Councillor\nGuida Esteves\nCouncillor Angela\nGunning",
              "Councillor Paul\nAbbey\nThe Mayor,\nCouncillor\nMarsha\nMoseley"]]
    names = ("Tim Anderson", "Ramsey Nagaty", "Dennis Booth", "James Walsh", "Fiona White", "Guida Esteves",
             "Angela Gunning", "Paul Abbey", "Marsha Moseley")
    found = votes.parse_tables([table], [Member(n, f"Councillor {n}", "Committee Member") for n in names])
    assert sides(found) == {"for": ["Tim Anderson", "Ramsey Nagaty", "Dennis Booth", "James Walsh", "Fiona White"],
                            "against": ["Guida Esteves", "Angela Gunning"],
                            "abstain": ["Paul Abbey", "Marsha Moseley"]}
    assert {v.name for v in found} == set(names)


def test_a_role_before_the_last_councillor_of_a_run_together_list_is_dropped():
    # the same, as one line: the role's own comma is no separator of the list's
    assert votes.split_names("Councillor Paul Abbey The Mayor, Councillor Marsha Moseley") == \
        ["Paul Abbey", "Marsha Moseley"]
    # ... and a list with its own separators keeps the role with the name after it, as before
    assert votes.split_names("the Deputy Mayor, Councillor Ed Foley and Councillor Smith")[1:] == ["Smith"]


# 4. A surname that is a title

def test_alderman_is_a_title_only_before_a_name_pembrokeshire():
    # W06000009: "Councillors Steve Alderman, Michelle Bateman, ..." read "Steve", and matched him only because
    # his own name lost "Alderman" the same way
    assert votes.split_names("Councillors Steve Alderman, Michelle Bateman and Josh Beynon") == \
        ["Steve Alderman", "Michelle Bateman", "Josh Beynon"]
    m = Matcher([Member("1", "Councillor Steve Alderman", "Committee Member"),
                 Member("2", "Councillor Jane Smith", "Committee Member")])
    assert [m.match(w) for w in ("Steve Alderman", "S Alderman", "Alderman", "Councillor Alderman")] == \
        ["1", "1", "1", "1"]
    # ... and before a name it is still a title: Northern Ireland's and the City of London's aldermen
    assert votes.split_names("Aldermen J Smith and Brown") == ["J Smith", "Brown"]
    assert [m.match(w) for w in ("Alderman Smith", "Alderman J Smith", "Ald. J Smith")] == ["2", "2", "2"]


def test_a_surname_that_is_a_title_word_keeps_its_initials():
    # two councillors Baillie at one council (Southampton): "J Baillie" lost the surname to the title Bailie's
    # spelling and was matched to neither
    m = Matcher([Member("1", "Councillor Ewan Baillie", "Committee Member"),
                 Member("2", "Councillor Fiona Baillie", "Committee Member")])
    assert (m.match("E Baillie"), m.match("F Baillie"), m.match("Baillie")) == ("1", "2", "")
    m = Matcher([Member("1", "Councillor Derek Town", "Committee Member"),
                 Member("2", "Councillor Kay Mayor", "Committee Member"),
                 Member("3", "Councillor Ann Lee", "Mayor")])
    assert (m.match("D Town"), m.match("K Mayor"), m.match("Councillor Mayor"), m.match("The Mayor")) == \
        ("1", "2", "2", "3")


# 5. A count that heads the vote before's own list (the follow-up to K9)

# the minutes' list against amendment 2.1, shortened: long enough that the vote before's list for is not in the extract
AGAINST = ("Alcock, Adam, Coles, Cowcher, Curtis, Gist, Grocott, Harding, Harmer, Holmes, Johnston, Juned, Keighley, "
           "Ostrander, Padgham and Skinner")

def test_the_abstentions_that_close_the_vote_before_are_not_this_votes_stratford_on_avon():
    # E07000221:6421:46973, amendments 2.1, 2.2 and 2.6: the amendments follow each other with no full stop between
    # them, so each vote's excerpt began inside the one before, and the "Abstentions 1 vote (namely, Councillor
    # Bromwich)" that closed it was taken for this vote's count of 4. The lists are shortened, and their counts with
    # them; the abstentions are the minutes' own
    def amendment(n: str, against: str, abstain: str) -> str:
        return (f"Amendment {n}\nFor the proposal\n2 votes\n(namely, Councillors Crump and Fleming)\nAgainst the "
                f"proposal {against}\n(namely, Councillors {AGAINST})\nAbstentions\n{abstain}\n")
    text = ("Thereafter a recorded vote was taken individually on the Liberal Democrat amendments, resulting as "
            "follows:\n" + amendment("2.0", "16\nvotes", "1 vote\n(namely, Councillor Bromwich)")
            + amendment("2.1", "16\nvotes", "4 votes\n(namely, Councillors Bromwich, Hatch, Parker and Passingham)")
            + amendment("2.2", "16\nvotes", "1 vote\n(namely, Councillor Bromwich)")
            + "The amendments therefore fell.\n")
    found = votes.parse(text, members("Crump", "Fleming", "Bromwich", "Hatch", "Parker", "Passingham",
                                      *re.split(r", | and ", AGAINST)))
    blocks: dict[int, list] = {}
    for v in found:
        blocks.setdefault(v.block, []).append(v)
    assert [sides(b)["abstain"] for b in blocks.values()] == [
        ["Bromwich"], ["Bromwich", "Hatch", "Parker", "Passingham"], ["Bromwich"]]
    assert [votes.refusal(b) for b in blocks.values()] == [None, None, None]


def test_a_count_that_heads_its_own_list_after_this_votes_heading_is_still_checked():
    # the same layout with a count that is wrong: printed after the vote's own heading, it is this vote's, and the
    # vote is left out
    text = ("A recorded vote was taken, resulting as follows:\nFor the proposal\n2 votes\n(namely, Councillors Crump "
            "and Fleming)\nAgainst the proposal 2\nvotes\n(namely, Councillors Alcock and Adam)\nAbstentions\n2 votes"
            "\n(namely, Councillor Bromwich)\n")
    found = votes.parse(text, members("Crump", "Fleming", "Alcock", "Adam", "Bromwich"))
    assert votes.refusal(found) and "Abstentions 2 votes" in votes.refusal(found)


# 6. An election set out as each nominee, a dash and their supporters

DARLINGTON = (
    "At the request of 5 Members, a\nnamed vote took place for the Chair/Vice Chair election of the\nfollowing "
    "Committees:\nChair\nof Adults Scrutiny Committee:\nCouncillor\nAnderson – Councillors Ali, Allen,\nAnderson, "
    "Baker. (4)\nCouncillor Tostevin -\nCouncillors Bartch, Crudass, Tostevin. (3)\n-\nCouncillor Dillon was not "
    "present at this time and\ntherefore did not cast a vote.\nCouncillor\nAnderson was duly elected as Chair of the\n"
    "Adults Scrutiny Committee for the Municipal Year 2025/2026 by 4\nvotes to 3.\nVice\nChair of Adults Scrutiny "
    "Committee:\nCouncillor Michael\nNicholson – Councillors Ali, Allen, Anderson, Baker. (4)\nCouncillor Mammolotti\n"
    "- Councillors Bartch, Crudass, Tostevin. (3)\nCouncillor Michael\nNicholson was duly elected as Vice Chair\nof "
    "the Adults Scrutiny Committee for the Municipal Year 2025/2026\nby 4 votes to 3.\n")


def test_an_election_of_nominees_after_a_dash_is_left_out_and_counted_darlington():
    # E06000005:2883:13194: fourteen elections of chairs and vice chairs, each set out as the nominees, a dash and
    # their supporters; none has a heading, so none was found, and none was counted on the status page. Shortened
    # to two elections, with their counts
    refused: list[str] = []
    assert votes.parse(DARLINGTON, members("Ali", "Allen", "Anderson", "Baker", "Bartch", "Crudass", "Tostevin"),
                       refused=refused) == []
    assert refused == [votes.ELECTION, votes.ELECTION]


def test_a_councillor_and_a_dash_is_no_election_without_a_named_vote_or_one_nominee():
    # minutes that name councillors after a dash and elect no one by a named vote count nothing
    plain = "Apologies were received from Councillor Anderson - Councillors Ali and Baker attended in his place.\n"
    refused: list[str] = []
    votes.parse(plain, members("Ali", "Baker", "Anderson"), refused=refused)
    assert refused == []
    # ... nor does an election with one nominee's supporters only
    one = ("A named vote took place for the election of the Chair:\nCouncillor Anderson – Councillors Ali, Allen. "
           "(2)\nCouncillor Anderson was duly elected.\n")
    votes.parse(one, members("Ali", "Allen", "Anderson"), refused=refused)
    assert refused == []
