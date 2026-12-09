"""The parser fixes found by checking the votes the K8 round left out (the research plan's K9; docs/DECISIONS.md, 76;
docs/research/unhide-check-2026-12.md), and a member whose surname is a title ("Steve Alderman", Pembrokeshire). Each
text is the minutes' own words, from the council's own document or the extract the site showed; where a list is
shortened, its printed counts are shortened with it. None of them may put a councillor on a side the minutes don't
(K2)."""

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
