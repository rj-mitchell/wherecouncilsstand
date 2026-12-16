"""Divisions as the City of London's Court of Common Council records them (parse/divisions.py): each side under "For
the Affirmative – 56" or "For the Negative – 18", the Aldermen and the Commoners apart, each member by surname and
initials, then the side's tellers. The general reader found no heading there, so the City had no named votes at all
(16 December 2026). The texts are in the Court's own layout, as the web service's minutes give it, shortened, with
made-up members. A division is kept only whole: both sides read, and each side's count the number of names read."""

from councils.parse import divisions, votes
from councils.parse.votes import Member

ATTENDANCE = [
    Member("1", "Alan Thorpe (Alderman)", "Aldermen"),
    Member("2", "Sir Roger Penhallow (Alderman)", "Aldermen"),
    Member("3", "Ann Jane Greystoke (Alderman & Sheriff)", "Aldermen"),
    Member("4", "Bryony Kettle, Deputy", "Commoners"),
    Member("5", "Tessa Ashby Clarke, Deputy", "Commoners"),
    Member("6", "Ruth Lord, OBE, Deputy", "Commoners"),
    Member("7", "Colin Dawlish", "Commoners"),
    Member("8", "Natasha Fenwick-Hale", "Commoners"),
    Member("9", "Peter Quarrie", "Commoners"),
    Member("10", "Diana Linfoot Wraxall", "Commoners"),
    Member("11", "The Rt Hon. The Lord Mayor, Alderman William Henry Ormsby", "Aldermen"),
]

DIVISION = """Upon the Motion being put, the
Lord Mayor declared it to be carried.
A Division subsequently being
demanded and granted, there appeared:-
For the
Affirmative – 6
Aldermen
Thorpe, A.
Penhallow, Sir Roger
Greystoke, A.J.,
Sheriff
Commoners
Kettle, B.
Ashby Clarke, T.,
Deputy
Lord, R., O.B.E., Deputy
Tellers for the affirmative
– Bryony Kettle (affirmative) and Peter Quarrie
(negative).
For the
Negative – 3
Commoners
Dawlish, C.
Fenwick-Hale, N.
Quarrie, P.
Tellers for the negative
– Colin Dawlish (negative) and Deputy Ruth Lord
(affirmative).
Abstentions were recorded from Diana Wraxall and Alderman William Ormsby.
Upon the results of the Division being announced, the Lord Mayor declared the Motion to be carried.
Resolved – That the Court agrees the proposals."""


def sides(found) -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    for v in found:
        out.setdefault(v.side, []).append((v.name, v.member_id))
    return out


def test_a_division_is_read_side_by_side_with_its_counts():
    refused: list[str] = []
    found, rest = divisions.read(DIVISION, ATTENDANCE, refused)
    assert refused == []
    assert sides(found) == {
        # the Aldermen and the Commoners on one side; a surname of two words joined again; "Lord" a surname here
        "for": [("A. Thorpe", "1"), ("Sir Roger Penhallow", "2"), ("A.J. Greystoke", "3"), ("B. Kettle", "4"),
                ("T. Ashby Clarke", "5"), ("R. Lord", "6")],
        "against": [("C. Dawlish", "7"), ("N. Fenwick-Hale", "8"), ("P. Quarrie", "9")],
        # those who abstained are named in a sentence after the tellers, with no count
        "abstain": [("Diana Wraxall", "10"), ("William Ormsby", "11")],
    }
    assert {(v.block, v.outcome, v.question) for v in found} == {(0, "carried", "motion")}
    assert "there appeared:- For the Affirmative – 6 Aldermen Thorpe, A." in found[0].excerpt
    assert "the Lord Mayor declared the Motion to be carried." in found[0].excerpt
    assert votes.refusal(found) is None         # extract.py's guard finds nothing to refuse in it
    # the division is taken out of the text the general reader then reads, the rest kept as it was
    assert "Affirmative" not in rest and "Tellers" not in rest
    assert rest.startswith("Upon the Motion being put, the\nLord Mayor declared it to be carried.")
    assert rest.rstrip().endswith("Resolved – That the Court agrees the proposals.")
    assert votes.parse(rest, ATTENDANCE) == []


def test_a_side_whose_names_dont_make_its_count_leaves_the_division_out():
    # the printed list's columns came apart, so a name lost its comma ("Penhallow Sir Roger") and ran into the one
    # before it: five names read where the minutes print six
    text = DIVISION.replace("Penhallow, Sir Roger", "Penhallow Sir Roger")
    refused: list[str] = []
    found, rest = divisions.read(text, ATTENDANCE, refused)
    assert found == [] and refused == [divisions.DIVISION_COUNTS]
    assert "Affirmative" not in rest and votes.parse(rest, ATTENDANCE) == []


def test_one_side_alone_is_left_out():
    text = DIVISION[:DIVISION.index("For the\nNegative")] + "Upon the results being announced, the Lord Mayor " \
        "declared the Motion to be carried."
    refused: list[str] = []
    found, _ = divisions.read(text, ATTENDANCE, refused)
    assert found == [] and refused == [divisions.DIVISION_ONE_SIDE]


def test_flattened_lists_and_honours_after_a_name():
    # 2019's minutes run the names on one line; an honour after a first name ("Baroness Patricia, Q.C.") is no new
    # name, and initials that look like an honour ("Quarrie, D.L.") are a name's
    text = ("A division being demanded and granted, there appeared:- For the Affirmative 3 ALDERMEN Greystoke, "
            "Baroness Ann, Q.C. COMMONERS Kettle, Ms, B. Quarrie, D.L. Tellers for the affirmative – (Affirmative) "
            "Bryony Kettle and Peter Quarrie (Negative). For the Negative 2 COMMONERS Dawlish, C., M.B.E., J.P. "
            "Wraxall, D.L. Tellers for the negative – Colin Dawlish (Negative) and Diana Wraxall (Affirmative). "
            "Whereupon the Lord Mayor declared the Motion to be lost.")
    refused: list[str] = []
    found, _ = divisions.read(text, ATTENDANCE, refused)
    assert refused == []
    assert {s: [n for n, _ in ns] for s, ns in sides(found).items()} == {
        "for": ["Baroness Ann Greystoke", "Ms B. Kettle", "D.L. Quarrie"], "against": ["C. Dawlish", "D.L. Wraxall"]}
    assert {v.outcome for v in found} == {"lost"}


def test_text_without_a_division_is_left_as_it_is():
    text = "The Motion was put and carried. For the affirmative reasons given, the Court agreed."
    assert not divisions.found_in(text)
    assert divisions.read(text, ATTENDANCE, []) == ([], text)


def test_abstentions_listed_with_their_count():
    # the Court's minutes from 2024 give those who abstained as a list of their own, with its count, and no tellers
    text = ("A Division being demanded and granted, there appeared:- For the Affirmative – 2 ALDERMEN Thorpe, A. "
            "COMMONERS Kettle, B. For the Negative – 2 COMMONERS Dawlish, C. Quarrie, P. Abstentions – 1 ALDERMEN "
            "Penhallow, Sir Roger Resolved – That the question be now put. Upon the Amendment being put, the Lord "
            "Mayor declared it to be lost.")
    refused: list[str] = []
    found, rest = divisions.read(text, ATTENDANCE, refused)
    assert refused == []
    assert sides(found) == {"for": [("A. Thorpe", "1"), ("B. Kettle", "4")],
                            "against": [("C. Dawlish", "7"), ("P. Quarrie", "9")],
                            "abstain": [("Sir Roger Penhallow", "2")]}
    assert rest.startswith("A Division being demanded and granted, there appeared:-")
    assert "Resolved – That the question be now put." in rest
    # a count that the names don't make leaves the division out
    refused = []
    found, _ = divisions.read(text.replace("Abstentions – 1", "Abstentions – 2"), ATTENDANCE, refused)
    assert found == [] and refused == [divisions.DIVISION_COUNTS]
