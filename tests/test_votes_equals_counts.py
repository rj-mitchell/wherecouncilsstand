"""Named votes whose lists end in a count after an equals sign (Bridgend, 2023): "For: Councillors ... and E Winstanley
= 26 votes Against: Councillors ... = 20 votes". The last name of each list was lost, and the count that closes one
list was read as the next side's ("26 votes Against"), so the count check left every such vote out (17 December
2026). The texts are in the council's own layout, shortened, with made-up members."""

from councils.parse import votes
from councils.parse.votes import Member

MEMBERS = [Member(str(n), f"Councillor {name}", "Committee Member") for n, name in enumerate(
    ["S Ashworth", "J Brindle", "K Coldwell", "M Dunmore", "P Elphick", "R Fairlie", "T Garrow"])]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.name)
    return out


def test_lists_closed_by_an_equals_sign_and_a_count():
    text = ("Following a Member request, a recorded vote was conducted, the result of which was as follows: "
            "For: Councillors S Ashworth, J Brindle and K Coldwell = 3 votes "
            "Against: Councillors M Dunmore, P Elphick and R Fairlie = 3 votes "
            "Abstentions: T Garrow "
            "The recommendations of the report were carried.")
    found = votes.parse(text, MEMBERS)
    assert sides(found) == {"for": ["S Ashworth", "J Brindle", "K Coldwell"],
                            "against": ["M Dunmore", "P Elphick", "R Fairlie"], "abstain": ["T Garrow"]}
    assert votes.refusal(found) is None


def test_a_count_after_an_equals_sign_the_names_dont_make_is_still_checked():
    text = ("A recorded vote was conducted, the result of which was as follows: "
            "For: Councillors S Ashworth and J Brindle = 3 votes "
            "Against: Councillors M Dunmore and P Elphick = 2 votes "
            "The motion was carried.")
    found = votes.parse(text, MEMBERS)
    assert not found or votes.refusal(found) is not None      # never published: 3 printed, 2 names
