"""Roll calls printed as a table, each side's heading and count above its column of names, which come out of the PDF
with the headings first and the columns after them, or the columns first (East Lothian, 2022 to 2026): "For (16):
Against (3): Councillors Akhtar, ... Yorkston Councillors Bruce, Collins, McGuire". The first column was read as the
last heading's, and the vote left out (17 December 2026). Each column now goes back under its heading, only where
every column holds exactly as many names as its heading's count. The texts are in the council's own layout,
shortened, with made-up members."""

from councils.parse import votes
from councils.parse.votes import Member

MEMBERS = [Member(str(n), f"Councillor {name}", "Committee Member") for n, name in enumerate(
    ["S Ashworth", "J Brindle", "K Coldwell", "M Dunmore", "P Elphick", "R Fairlie", "T Garrow"])]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.member_id)
    return out


def published(text: str) -> dict[str, list[str]]:
    found = votes.parse(text, MEMBERS)
    assert found and votes.refusal(found) is None
    return sides(found)


def test_headings_first_then_the_columns():
    text = ("The Provost moved to the roll call vote on the revised amendment: For (3): Against (2): "
            "Councillors Ashworth, Brindle, Coldwell Councillors Dunmore, Elphick "
            "The revised amendment was therefore carried.")
    assert published(text) == {"for": ["0", "1", "2"], "against": ["3", "4"]}


def test_columns_first_then_the_headings():
    text = ("The Provost then moved to the roll call vote on the report recommendations: "
            "Councillors Ashworth, Brindle and Coldwell Councillors Dunmore, Elphick Councillor Garrow "
            "For (3): Against (2): Abstentions (1): Decision The Council agreed to note the report.")
    assert published(text) == {"for": ["0", "1", "2"], "against": ["3", "4"], "abstain": ["6"]}


def test_bare_headings_then_their_counts_then_the_columns():
    text = ("The Provost then moved to the roll call vote on the motion: For: Against: Abstentions: 1 4 2 "
            "(Councillor Ashworth) (Councillors Brindle, Coldwell, Dunmore and Elphick) (Councillors Fairlie, Garrow) "
            "The motion therefore fell.")
    assert published(text) == {"for": ["0"], "against": ["1", "2", "3", "4"], "abstain": ["5", "6"]}


def test_counts_after_dashes_and_a_side_with_none():
    text = ("He moved to a roll call vote on the motion: For – 2 Against – 3 "
            "(Councillors Ashworth and Brindle) (Councillors Coldwell, Dunmore and Elphick) "
            "The clerk confirmed that the motion was rejected by 3 votes to 2.")
    assert published(text) == {"for": ["0", "1"], "against": ["2", "3", "4"]}
    text = ("The roll call vote on the amendment: For: 3 Against: Abstentions: 1 0 "
            "(Councillors Ashworth, Brindle, Coldwell) (Councillor Dunmore) The amendment was therefore carried.")
    assert published(text) == {"for": ["0", "1", "2"], "against": ["3"]}


def test_columns_that_dont_make_the_counts_are_never_published():
    text = ("The Provost moved to the roll call vote on the amendment: For (3): Against (2): "
            "Councillors Ashworth, Brindle Councillors Coldwell, Dunmore, Elphick The amendment fell.")
    found = votes.parse(text, MEMBERS)
    assert not found or votes.refusal(found) is not None
