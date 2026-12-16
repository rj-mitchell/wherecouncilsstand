"""Named votes written as a count, a side, then the names in brackets (Norwich): "with 6 members voting in favour
(Councillors ...) and 27 members voting against (Councillors ...)". The general reader found no heading there, and
its "namely" form wants "votes (namely, ...)", so Norwich's named votes, its budget meetings' among them, were not read
(16 December 2026). The texts are in the council's own layout, shortened, with made-up members."""

from councils.parse import votes
from councils.parse.votes import Member

MEMBERS = [Member(str(n), f"Councillor {name}", "Committee Member") for n, name in enumerate(
    ["Ashworth", "Brindle", "Coldwell", "Dunmore", "Elphick", "Fairlie", "Garrow", "Hennessy"])]


def sides(found) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for v in found:
        out.setdefault(v.side, []).append(v.name)
    return out


def test_counts_then_names_in_brackets():
    text = ("Councillor Ashworth moved and Councillor Brindle seconded the following amendment. On being put to the "
            "vote with 3 members voting in favour (Councillors Ashworth, Brindle and Coldwell) and 4 members voting "
            "against (Councillors Dunmore, Elphick, Fairlie and Garrow) voting against and 1 abstention (Councillors "
            "Hennessy) the amendment was lost. Debate followed.")
    found = votes.parse(text, MEMBERS)
    assert sides(found) == {"for": ["Ashworth", "Brindle", "Coldwell"],
                            "against": ["Dunmore", "Elphick", "Fairlie", "Garrow"], "abstain": ["Hennessy"]}
    assert all(v.member_id for v in found) and {v.block for v in found} == {0}
    assert votes.refusal(found) is None


def test_with_a_count_and_no_word_members():
    text = ("With 2 voting in favour (Councillors Dunmore and Elphick) and 2 against (Councillors Ashworth and "
            "Brindle) and no abstentions it was: RESOLVED to adjourn debate on this motion.")
    found = votes.parse(text, MEMBERS)
    assert sides(found) == {"for": ["Dunmore", "Elphick"], "against": ["Ashworth", "Brindle"]}


def test_a_count_the_names_dont_make_is_refused_by_the_guard():
    # a page's header inside the brackets ("Council – 23 February 2021") is read as a name, or a name is lost: the
    # count printed beside the side then leaves the vote out (extract.py, ``votes.refusal``)
    text = ("RESOLVED, with 4 members voting in favour (Councillors Ashworth, Brindle and Coldwell) and 1 "
            "abstention (Councillors Hennessy) to approve the budget.")
    found = votes.parse(text, MEMBERS)
    assert votes.refusal(found) is not None


def test_a_count_alone_is_no_named_vote():
    text = "RESOLVED, with 31 members voting in favour and 3 abstaining, to approve the response."
    assert votes.parse(text, MEMBERS) == []
