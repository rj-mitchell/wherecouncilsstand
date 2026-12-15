"""The reader for strategic authorities' own websites (sources/docsite.py), on pages saved from Tees Valley's, Hull and
East Yorkshire's, Cumbria's and Hampshire and the Solent's sites in November 2026, and the opening of minutes
published there."""

from datetime import date
from pathlib import Path

from councils import authority, committees
from councils.registry import councils
from councils.sources import docsite
from councils.sources.docsite import Document, Meeting

FIXTURES = Path(__file__).parent / "fixtures" / "docsite"
TV, HEY, CUMBRIA, HS = "E47000006", "E47000016", "SA-CUMBRIA", "SA-HAMPSHIRE-SOLENT"
TV_PAGE = "https://teesvalley-ca.gov.uk/about/leadership/cabinet-boards-committees/meetings/cabinet-meetings-and-papers/"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def minutes(name: str) -> list[docsite.Attendee]:
    return docsite.attendees(page(f"{name}_minutes.txt"))


def test_registry_and_committees():
    for gss in (TV, HEY, CUMBRIA, HS):
        c = councils()[gss]
        assert (c.system, c.modgov_status, c.reason) == ("docsite", "ok", "")
        own = docsite.sites()[gss]
        assert [committees.kind(x.title, gss) for x in own] == ["board", "scrutiny"]
    assert committees.kind("Audit & Governance Committee", TV) is None
    assert committees.kind("Transport Committee", TV) is None


def test_dates():
    assert docsite.leading_date("31st July 2026") == date(2026, 7, 31)
    assert docsite.leading_date("28 September 2026 @ 2.30pm Venue: Portsmouth Guildhall") == date(2026, 9, 28)
    assert docsite.leading_date("14th May 2025 (Extraordinary Meeting)") == date(2025, 5, 14)
    assert docsite.leading_date("Previous meetings 28 September 2026") is None
    assert docsite.text_date("2025.09.26 - Executive Board") == date(2025, 9, 26)
    assert docsite.text_date("Cumbria Combined Authority Board: 17 July 2026") == date(2026, 7, 17)
    d = docsite.document_dates
    assert date(2026, 9, 25) in d("Draft Minutes", "https://x/Draft-TVCA-Cabinet-minutes-25th-Sept-2026.pdf")
    assert date(2019, 6, 28) in d("Minutes", "https://x/2023/05/Minutes-280619.pdf")
    assert date(2025, 6, 18) in d("Minutes", "https://x/Confirmed-Minutes-OS-18.06.25.pdf")
    # Hampshire and the Solent's files start with the year, month and day
    assert date(2026, 9, 28) in d("Draft HSCCA Board Minutes", "https://x/2026/11/260928_Board-Minutes-Final.pdf")
    assert date(2025, 9, 26) in d("Access minutes here", "https://x/downloads/file/142/20250926-heyca-executive-board-minutes")


def test_sections_page_and_minutes_chosen():
    ms = docsite.parse_sections(page("teesvalley_cabinet_archive.html"), TV_PAGE)
    by = {m.date: m for m in ms}
    assert len(ms) == 39 and min(by) == date(2019, 6, 28) and max(by) == date(2026, 3, 20)
    ms.sort(key=lambda m: m.date)

    def chosen(d: date) -> list[str]:
        n = next(i for i, m in enumerate(ms) if m.date == d)
        return [x.url.rsplit("/", 1)[-1] for x in docsite.choose_minutes(ms[n], ms[n + 1:])]

    assert chosen(date(2019, 6, 28)) == ["Minutes-280619.pdf"]
    # the approved minutes, not the draft on the next meeting's agenda
    assert chosen(date(2024, 3, 15)) == ["Final-Cabinet-minutes-15th-March-2024-1.pdf"]
    # the annual meeting's minutes and the ordinary meeting's, held the same day
    assert chosen(date(2025, 6, 27)) == ["AGM-minutes-27-June-2025-1.pdf", "Cabinet-minutes-27-June-2025-2.pdf"]
    # no minutes of its own: the draft attached to the next meeting
    assert chosen(date(2024, 12, 20)) == ["003-DRAFT-Cabinet-minutes-20th-December-2024-1.pdf"]
    assert chosen(date(2025, 5, 14)) == []


def test_minutes_with_another_meetings_date_are_not_taken():
    own = Meeting(date(2025, 10, 15), "p", [Document("Minutes", "https://x/2025/12/DRAFT-Minutes-OS-19-November-2025.pdf")])
    assert docsite.choose_minutes(own, []) == []
    undated = Meeting(date(2026, 7, 17), "p", [Document("Board minutes", "https://x/minutes.pdf"),
                                               Document("Agenda", "https://x/agenda.pdf")])
    assert docsite.choose_minutes(undated, []) == [undated.documents[0]]


def test_sections_page_on_hampshire_and_the_solent():
    ms = docsite.parse_sections(page("hampshire_solent_board.html"), "https://hantsandsolent-ca.gov.uk/b/")
    by = {m.date: m for m in ms}
    assert set(by) == {date(2026, 7, 13), date(2026, 9, 28), date(2026, 11, 16), date(2027, 1, 11), date(2027, 3, 8)}
    assert [d.url.rsplit("/", 1)[-1] for d in docsite.choose_minutes(by[date(2026, 9, 28)], [])] == \
        ["260928_Board-Minutes-Final.pdf"]


def test_listing_pages():
    base = "https://www.cumbria-ca.gov.uk/committees/meetings-agendas-and-minutes/" \
           "cumbria-combined-authority-board-agendas-and-minutes"
    got, more = docsite.parse_listing(page("cumbria_board.html"), base, "Cumbria Combined Authority Board")
    assert got[0] == (date(2026, 3, 18), f"{base}/cumbria-combined-authority-board-18-march-2026")
    assert len(got) == 10 and more == [f"{base}?page=1"]       # the year filters aren't followed
    docs = docsite.parse_meeting_page(page("cumbria_board_2026-07-17.html"), f"{base}/x")
    assert [d.label for d in docs] == ["Cumbria Combined Authority Board agenda - 17 July 2026",
                                       "Cumbria Combined Authority Board minutes - 17 July 2026"]
    hey = "https://www.hullandeastyorkshire.gov.uk/directory/1/meetings/category/"
    got, more = docsite.parse_listing(page("hey_executive_board.html"), f"{hey}2", "Executive Board")
    assert got == [] and more == [f"{hey}15", f"{hey}8", f"{hey}21"]       # council years
    got, _ = docsite.parse_listing(page("hey_executive_board_2025-26.html"), f"{hey}8", "Executive Board")
    assert len(got) == 10 and got[3][0] == date(2025, 9, 26)
    docs = docsite.parse_meeting_page(page("hey_executive_board_2025-09-26.html"), "https://www.hullandeastyorkshire.gov.uk/r")
    m = Meeting(date(2025, 9, 26), "r", docs)
    assert [d.url.rsplit("/", 1)[-1] for d in docsite.choose_minutes(m, [])] == ["20250926-heyca-executive-board-minutes"]


def _people(found: list[docsite.Attendee]) -> list[tuple[str, str, str]]:
    return [(a.name, a.role, a.attendance) for a in found]


def test_attendance_with_a_column_of_roles():
    found = minutes("teesvalley_cabinet_2025-07-25")
    assert [(a.name, a.representing) for a in found] == [
        ("Mayor Ben Houchen", "Tees Valley Mayor"), ("Councillor Brenda Harrison", "Leader Hartlepool Borough Council"),
        ("Mayor Chris Cooke", "Leader, Middlesbrough Council"),
        ("Councillor Alec Brown", "Leader, Redcar and Cleveland Borough Council"),
        ("Councillor Lisa Evans", "Leader, Stockton-on-Tees Borough Council")]     # officers aren't kept
    found = minutes("teesvalley_cabinet_2022-07-22")      # the roles come after the list, past the first minute number
    assert [(a.name, a.representing) for a in found if a.attendance == "Present"][5:] == [
        ("Councillor Mieka Smiles", "Deputy Mayor of Middlesbrough"), ("Siobhan McAllen", "Chair of Tees Valley LEP")]
    assert ("Mayor Andy Preston", "", "Apologies") in _people(found)
    # councillors among "Officers and Others in Attendance" are kept; officers aren't
    assert [a.name for a in found if a.attendance == "In attendance"] == ["Councillor John Hobson",
                                                                          "Councillor Sandra Smith"]
    found = minutes("teesvalley_cabinet_2019-06-28")
    assert ("Mayor Andy Preston", "Mayor of Middlesbrough") in [(a.name, a.representing) for a in found]
    assert ("Darren Holbeck", "Associate member", "Present") in _people(found)
    # the apologies are local enterprise partnership members and officers, not written as councillors: not kept
    assert not any(a.attendance == "Apologies" for a in found)


def test_attendance_with_councils_in_brackets():
    found = minutes("teesvalley_scrutiny_2025-06-18")
    assert len(found) == 12
    assert (found[0].name, found[0].role, found[0].representing) == ("Councillor Ian Blades", "Chair",
                                                                     "Middlesbrough Council")
    assert found[8].name == "Councillor Margaret O'Donoghue"


def test_attendance_in_sentences():
    assert _people(minutes("hey_executive_board_2025-09-26")) == [
        ("Mayor Luke Campbell", "", "Present"), ("Councillor Handley", "", "Present"),
        ("Councillor Ross", "", "Present"), ("Councillor Tock", "Substitute", "Present"),
        ("Councillor Tucker", "", "Present"), ("J. Eastcote", "", "Present"), ("J. Alderwick", "", "Present"),
        ("J. Swiftwood", "", "Present"), ("Councillor Dad", "", "Apologies")]
    assert minutes("hey_executive_board_2025-09-26")[5].representing == "Humberside Police and Crime Commissioner"
    assert _people(minutes("cumbria_board_2026-07-17")) == [
        ("Councillor M Fryer", "Chair", "Present"), ("Councillor J Brook", "Vice Chair", "Present"),
        ("Councillor L Hinton", "", "Present"), ("Councillor A Jarvis", "", "Present")]
    assert _people(minutes("hampshire_solent_board_2026-09-28")) == [
        ("Councillor Adams-King", "Chair", "Present"), ("Councillor Bacon", "Vice Chair", "Present"),
        ("Councillor Bogle", "", "Present"), ("Councillor Madgwick", "", "Present"),
        ("Councillor Pitt", "", "Present"), ("Councillor Neighbour", "", "In attendance")]
    found = _people(minutes("hampshire_solent_scrutiny_2026-10-12"))
    assert found[-3:] == [("Councillor Gerald Vernon-Jackson", "Substitute", "Present"),
                          ("Councillor Steve Andrews", "", "Apologies"), ("Councillor Reuben Loake", "", "Apologies")]
    assert ("Councillor Paul Kenny", "Vice Chair", "Present") in found


def test_members_classified(tmp_path):
    """Councillors and the mayor are named; a police and crime commissioner and business board chairs are counted
    but not named (decision 20)."""
    d = date(2025, 9, 26)
    rows = [{"meeting_id": "m", "gss": HEY, "date": d, "year": 2025, "member_id": docsite.cmis.slug(a.name),
             "member_type": "", "name": a.name, "role": a.role, "attendance": a.attendance, "party_label": "",
             "ward": "", "representing": a.representing} for a in minutes("hey_executive_board_2025-09-26")]
    out, removed = authority.classify(rows, councils()[HEY], tmp_path)
    roles = [(a["name"], a["member_role"]) for a in out]
    assert roles[0] == ("Mayor Luke Campbell", "mayor") and out[0]["party"] == "REF"
    assert ("Councillor Tock", "substitute") in roles
    assert [r for n, r in roles if n == "[name removed]"] == ["appointed"] * 3
    assert set(removed) == {"J. Alderwick", "J. Swiftwood", "J. Eastcote"}
    assert authority.remove_names("J. Eastcote asked about policing.", removed) == "[name removed] asked about policing."
    # a councillor named with the council in a column beside them is that council's member
    a = {"meeting_id": "m", "gss": TV, "date": d, "year": 2025, "member_id": "x", "member_type": "",
         "name": "Councillor Brenda Harrison", "role": "", "attendance": "Present", "party_label": "", "ward": "",
         "representing": docsite.representing_council("Leader Hartlepool Borough Council")}
    out, _ = authority.classify([a], councils()[TV], tmp_path)
    assert (out[0]["home_gss"], out[0]["member_role"]) == ("E06000001", "constituent")


def test_attendance_with_councils_after_commas():
    """Tees Valley's scrutiny minutes of 8 November 2023 write each member's council after a comma. A council is never
    read as a person (it would then be removed from the minutes as an appointed member's name)."""
    text = """Present

Members:

 Councillor Ian Haszeldine, (Chair) Darlington Borough Council

 Councillor Margaret O'Donoghue, Redcar and Cleveland Borough Council

 Councillor Steve Nelson, (Vice Chair) Hartlepool Borough Council

Officers in attendance:

 Tom Bramley, TVCA Assistant Director of Infrastructure

Apologies for absence:

Mayor Ben Houchen, Tees Valley Mayor, Councillor Stephen Harker, Darlington Borough Council,
Councillor Dennis McCabe, Middlesbrough Council, and Councillor Glyn Nightingale, Redcar
and Cleveland Borough Council.

 OSC
12/23
"""
    found = docsite.attendees(text)
    assert [(a.name, a.role, a.attendance, a.representing) for a in found] == [
        ("Councillor Ian Haszeldine", "Chair", "Present", "Darlington Borough Council"),
        ("Councillor Margaret O'Donoghue", "", "Present", "Redcar and Cleveland Borough Council"),
        ("Councillor Steve Nelson", "Vice Chair", "Present", "Hartlepool Borough Council"),
        ("Mayor Ben Houchen", "", "Apologies", "Tees Valley Mayor"),
        ("Councillor Stephen Harker", "", "Apologies", "Darlington Borough Council"),
        ("Councillor Dennis McCabe", "", "Apologies", "Middlesbrough Council"),
        ("Councillor Glyn Nightingale", "", "Apologies", "Redcar and Cleveland Borough Council")]


def test_councillors_without_their_council_are_found_at_home(tmp_path):
    """"Cllr M Fryer" and "Councillor Brook" are matched to their councils' stored records by surname and initial,
    taking their full name, council and party on the date; two who fit, or none, match nothing."""
    from councils import store

    d = date(2026, 7, 17)
    rows = {"E06000063": [("145", "Councillor Mark Fryer", "LAB"), ("170", "Councillor Lisa Hinton", "LAB"),
                          ("300", "Councillor Anne Brook", "CON")],
            "E06000064": [("2745", "Councillor Jonathan Brook", "LD")]}
    for gss, people_ in rows.items():
        store.parquet.write(tmp_path, "meetings", gss, [{"meeting_id": f"{gss}:1", "gss": gss, "kind": "council",
                                                         "date": date(2026, 5, 20), "year": 2026}])
        store.parquet.write(tmp_path, "attendance", gss, [
            {"meeting_id": f"{gss}:1", "gss": gss, "date": date(2026, 5, 20), "year": 2026, "member_id": mid,
             "member_type": "", "name": name, "role": "", "attendance": "Present", "party_label": party,
             "party": party, "ward": ""} for mid, name, party in people_])
    assert authority.find_member(tmp_path, CUMBRIA, "Councillor M Fryer", d) == ("E06000063", "145", "Mark Fryer")
    assert authority.find_member(tmp_path, CUMBRIA, "Councillor J Brook", d) == ("E06000064", "2745",
                                                                                  "Jonathan Brook")
    assert authority.find_member(tmp_path, CUMBRIA, "Councillor Brook", d) is None      # two Brooks
    assert authority.find_member(tmp_path, CUMBRIA, "Councillor Smith", d) is None
    assert authority.find_member(tmp_path, CUMBRIA, "Councillor M Fryer", date(2028, 1, 1)) is None   # over a year
    att = [{"meeting_id": "m", "gss": CUMBRIA, "date": d, "year": 2026, "member_id": "x", "member_type": "",
            "name": "Councillor Mark Fryer", "role": "Chair", "attendance": "Present", "party_label": "", "ward": "",
            "representing": "Cumberland Council"}]
    out, _ = authority.classify(att, councils()[CUMBRIA], tmp_path)
    assert (out[0]["member_role"], out[0]["party"], out[0]["party_source"]) == ("constituent", "LAB", "home council")


def test_roles_wrapped_onto_two_lines():
    """Tees Valley's cabinet of 25 September 2026: roles in the column wrap onto a second line ("Mayor of
    Middlesbrough, Middlesbrough" / "Council")."""
    text = """ATTENDEES

Members

Mayor Ben Houchen (Chair)
Councillor Stephen Harker
Councillor Dave Bruce
Mayor Chris Cooke

Councillor Alec Brown
Councillor Paul Rowling

Matthew Orrell

Officers

Tom Bramley

Tees Valley Mayor
Leader, Darlington Borough Council
Leader, Hartlepool Borough Council
Mayor of Middlesbrough, Middlesbrough
Council
Leader, Redcar and Cleveland Borough Council
Deputy Leader, Stockton-on-Tees Borough
Council
Chair of the Business Board

Chief Executive, Tees Valley Combined
Authority

Anything is possible
"""
    found = {a.name: a.representing for a in docsite.attendees(text)}
    assert found["Mayor Chris Cooke"] == "Mayor of Middlesbrough, Middlesbrough Council"
    assert found["Councillor Paul Rowling"] == "Deputy Leader, Stockton-on-Tees Borough Council"
    assert found["Matthew Orrell"] == "Chair of the Business Board" and "Tom Bramley" not in found
    assert docsite.representing_council(found["Mayor Chris Cooke"]) == "Middlesbrough Council"
    assert docsite.representing_council(found["Councillor Paul Rowling"]) == "Stockton-on-Tees Borough Council"
    assert docsite.representing_council("Mayor of Middlesbrough") == "Middlesbrough"


# Councils that publish on their own websites (decision 41): who was there, from the council's list of members

def _held(names: list[str], year: int = 2025, gss: str = "E07000210"):
    from councils.reference import lists

    key = lists.council_key(councils()[gss].name)
    return lists.Lists({year: {key: [lists.Listed(n, "IND", "Independent / Other") for n in names]}})


MEMBERS = ["Ann North", "Bill South", "Mary East", "Mark East", "Jane West", "Carl Hall"]
MOLE_VALLEY = "E07000210"


def test_a_councils_members_are_read_from_a_list_in_a_sentence_and_officers_are_never_stored():
    text = ("MINUTES of the meeting of the COUNCIL held at the Town Hall on 14 October 2025\n\n"
            "Present: Councillors A North (Chair), B South, Mary East, J West and C Hall\n\n"
            "Officers: Pat Clerk (Chief Executive), Sam Hall (Monitoring Officer)\n\n"
            "Apologies for absence: Councillor Mark East\n\n1. Declarations of interest\nNone.\n")
    got = docsite.members_attending([text], MOLE_VALLEY, date(2025, 10, 14), _held(MEMBERS))
    by = {name: (role, att) for name, role, att in got}
    assert {n for n, (_, att) in by.items() if att == "Present"} == {
        "Councillor Ann North", "Councillor Bill South", "Councillor Mary East", "Councillor Jane West",
        "Councillor Carl Hall"}
    assert by["Councillor Mark East"][1] == "Apologies"
    assert not any("Clerk" in n or "Sam" in n for n in by)       # not the officers, though one shares a surname


def test_a_councils_members_are_read_from_a_name_to_a_line_too():
    text = ("Minutes of Full Council\n10 March 2026\n\nPRESENT\nCouncillor Ann North (Mayor)\nCouncillor Bill South\n"
            "Cllr Jane West\nCouncillor Carl Hall\n\nIN ATTENDANCE\nJo Bloggs, Democratic Services Officer\n\n"
            "APOLOGIES\nCouncillor Mary East\n\n1 MINUTES\nThe minutes were approved.\n")
    got = docsite.members_attending([text], MOLE_VALLEY, date(2026, 3, 10), _held(MEMBERS))
    assert sorted(n for n, _, att in got if att == "Present") == [
        "Councillor Ann North", "Councillor Bill South", "Councillor Carl Hall", "Councillor Jane West"]
    assert [n for n, _, att in got if att == "Apologies"] == ["Councillor Mary East"]


def test_two_members_one_name_could_be_are_left_out_and_without_a_list_no_one_is_stored():
    text = "Present: Councillors M East, A North and B South\n\n1. Minutes\n"
    got = docsite.members_attending([text], MOLE_VALLEY, date(2025, 10, 14), _held(MEMBERS))
    assert sorted(n for n, _, _ in got) == ["Councillor Ann North", "Councillor Bill South"]   # which East isn't known
    assert docsite.members_attending([text], MOLE_VALLEY, date(2025, 10, 14), None) == []
    assert docsite.members_attending([text], MOLE_VALLEY, date(2025, 10, 14), _held(MEMBERS, gss="E07000209")) == []


def test_headings_printed_before_their_lists_still_give_the_members_present():
    """Rossendale's council minutes, as they come out of the PDF: both headings, then the members, then the
    officers. (The names here are made up.)"""
    text = ("MINUTES OF:\n\nTHE COUNCIL OF THE BOROUGH\n\nDATE OF MEETING:\n\n8th July 2026\n\nPRESENT:\n\n"
            "IN ATTENDANCE:\n\nThe Mayor Councillor North (in the Chair)\nCouncillors South (in part), M.East, "
            "West and Hall.\n\nPat Clerk, Chief Executive / Head of Paid Service\nSam Hall, Director\n\n"
            "1.\n\nAPOLOGIES FOR ABSENCE\nCouncillor Mark East.\n\n2.\n\nMINUTES\n")
    got = {n: att for n, _, att in docsite.members_attending([text], MOLE_VALLEY, date(2026, 7, 8),
                                                             _held(MEMBERS, year=2026))}
    assert got == {"Councillor Ann North": "Present", "Councillor Bill South": "Present",
                   "Councillor Jane West": "Present", "Councillor Carl Hall": "Present",
                   "Councillor Mark East": "Apologies"}          # "M.East" could be either East: left out as present


def test_a_mayor_named_in_brackets_and_initials_before_surnames_are_read():
    """Nuneaton and Bedworth's layout: "Present", no colon, the mayor's name in brackets, then initials."""
    text = ("COUNCIL\n\n1st July 2026\n\nThe ordinary meeting of the Council was held on Wednesday, 1st July 2026.\n\n"
            "Present\n\nThe Mayor (Councillor C. Hall)\n\nCouncillors, A. North, B. South,\nJ. West and Mary East.\n\n"
            "Apologies were received from Councillor Mark East.\n\n15 Minutes\n")
    got = {n: att for n, _, att in docsite.members_attending([text], MOLE_VALLEY, date(2026, 7, 1),
                                                             _held(MEMBERS, year=2026))}
    assert [n for n, att in got.items() if att == "Present"] == [
        "Councillor Carl Hall", "Councillor Ann North", "Councillor Bill South", "Councillor Jane West",
        "Councillor Mary East"]


def test_the_minutes_beside_papers_for_items_of_business_are_the_meetings_own():
    """Jadu's meetings pages (Highland): "Download the Minutes" with no date, beside papers that are other
    committees' minutes."""
    d = date(2026, 9, 17)
    own = Document("Download the Minutes", "https://x/download/meetings/id/87853/Download%2520the%2520Minutes")
    papers = [Document("Item 18. Volume of Minutes", "https://x/download/meetings/id/87548/Item%252018"),
              Document("Item 19. Minutes of Meetings not included in the Volume", "https://x/download/meetings/id/9")]
    assert docsite.choose_minutes(Meeting(d, "https://x/m/1", [own] + papers), []) == [own]
    assert docsite.choose_minutes(Meeting(d, "https://x/m/1", papers), []) == []      # not one of two papers
    two = [own, Document("Download the Minutes of the special meeting", "https://x/download/meetings/id/2/Minutes")]
    assert docsite.choose_minutes(Meeting(d, "https://x/m/1", two + papers), []) == []  # nor one of two undated


def test_papers_labelled_by_their_items_number_and_another_bodys_minutes_of_the_same_day():
    """Highland, December 2026: newer pages label papers by the item's number alone ("12. Confirmation of Minutes",
    "15. Minutes": a sub-committee's minutes), and a meeting's next meeting may hold another body's minutes of the same
    day as a paper ("Item 3ii. Draft Minute - Economy and Infrastructure Committee - 29 May 2025")."""
    d = date(2026, 5, 14)
    own = Document("Download the Minutes", "https://x/download/meetings/id/87181/Download%2520the%2520Minutes")
    numbered = [Document("12. Confirmation of Minutes", "https://x/download/meetings/id/86852/12"),
                Document("13. Minutes of Meetings of Committees", "https://x/download/meetings/id/86853/13"),
                Document("10.i Central Safety Committee Minutes", "https://x/download/meetings/id/86854/10i")]
    assert docsite.choose_minutes(Meeting(d, "https://x/m/1", [own] + numbered), []) == [own]
    assert docsite.choose_minutes(Meeting(d, "https://x/m/1", numbered[1:2]), []) == []    # "15. Minutes" alone
    # a date is no item's number
    dated = Document("12 May 2026 Minutes", "https://x/download/meetings/id/3/m")
    assert docsite.choose_minutes(Meeting(date(2026, 5, 12), "https://x/m/2", [dated]), []) == [dated]
    # the meeting's own undated minutes before a paper put to the next meeting carrying its date
    day = date(2025, 5, 29)
    own = Document("Read the Minutes", "https://x/download/meetings/id/85310/Read%2520the%2520Minutes")
    other = Document("Item 3ii. Draft Minute - Economy and Infrastructure Committee - 29 May 2025",
                     "https://x/download/meetings/id/85400/Item%25203ii")
    later = [Meeting(date(2025, 6, 12), "https://x/m/4", [other])]
    assert docsite.choose_minutes(Meeting(day, "https://x/m/3", [own]), later) == [own]


def test_councils_read_from_their_own_meetings_pages_are_set_up():
    """Decision 41: Highland, Hartlepool, Nuneaton and Bedworth, and Rossendale (Jadu's meetings pages), and East
    Cambridgeshire (LocalGov Drupal's list of meetings, which writes its dates day first)."""
    assert docsite.text_date("Full Council 15/10/2026") == date(2026, 10, 15)
    assert docsite.text_date("Finance and Assets Committee 26/11/2026 26 November 2026 4:30 pm") == date(2026, 11, 26)
    assert docsite.text_date("2025.09.26 - Executive Board") == date(2025, 9, 26)      # year first, as before
    for gss, kinds in (("S12000017", ["council", "policy"]), ("E06000001", ["council", "policy", "policy"]),
                       ("E07000219", ["council", "cabinet"]), ("E07000125", ["council", "cabinet"]),
                       ("E07000009", ["council", "policy"])):
        c = councils()[gss]
        assert (c.system, c.modgov_status, c.is_authority) == ("docsite", "ok", False), gss
        own = docsite.sites()[gss]
        assert [committees.kind(x.title, gss) for x in own] == kinds
        assert all(x.layout in ("listing", "packs") and ("/meetings?" in x.pages[0] or "committees=" in x.pages[0]) for x in own)


# More councils' own websites (30 November 2026): Causeway Coast and Glens, Dundee and Pendle

class Pages:
    """A site that serves the pages it is given, and counts what it is asked for."""

    refetch_days, lists, settings = 120, None, None

    def __init__(self, pages: dict[str, str]):
        self.pages, self.asked = pages, []

    def page(self, url: str, max_age_days: float | None = None) -> str:
        self.asked.append(url)
        return self.pages[url]


def test_a_list_already_narrowed_to_one_committee_takes_every_dated_link_and_follows_a_scripted_pager():
    """Causeway Coast and Glens (Craft CMS): "?category=67106" lists full council alone, under names that don't
    name the committee, and its pager changes the page by script, linking nowhere."""
    url = "https://x.gov.uk/council/minutes?category=67106"
    first = ('<main><a href="/council/minutes/3-november-2026-the-council-meeting">3 November 2026 The Council Meeting '
             'Agenda Minutes</a><a href="/council/minutes/1-june-2026-the-annual-meeting">1 June 2026 The Annual '
             'Meeting</a><a href="/council/minutes/legacy-council-minutes">Legacy Council Minutes</a>'
             '<a href="#" sprig s-val:page="2">2</a><a href="#" sprig s-val:page="3">3</a></main>')
    meetings, more = docsite.parse_listing(first, url, "Full Council", filtered=True)
    assert meetings == [(date(2026, 11, 3), "https://x.gov.uk/council/minutes/3-november-2026-the-council-meeting"),
                        (date(2026, 6, 1), "https://x.gov.uk/council/minutes/1-june-2026-the-annual-meeting")]
    assert more == [url + "&page=2", url + "&page=3"]
    # a page of the list replaces its own number, and never adds a second
    assert docsite.parse_listing(first, url + "&page=2", "Full Council", filtered=True)[1] == more
    # without the filter in its address, a list names the committee in each link, as before
    assert docsite.parse_listing(first, url, "Full Council")[0] == []


def test_a_paper_on_a_meetings_own_agenda_is_never_its_minutes():
    """Causeway Coast and Glens puts the last meeting's minutes, and other committees', to each council meeting as
    papers whose file names carry both dates; the meeting's own are "Download Minutes"."""
    d, base = date(2026, 11, 3), "https://x.gov.uk/assets/"
    last = Document("copy attached", base + "261103-CM-Item-5-261006-Council-Meeting-unconfirmed-final.pdf")
    planning = Document("copy attached", base + "261103-CM-Item-6-260923-Planning-Committee-Minutes-Final-Confirmed.pdf")
    own = Document("Download Minutes", base + "261103-Council-Meeting-FINAL-Unconfirmed.pdf")
    november = Meeting(d, "https://x.gov.uk/m/3-november", [last, planning, own])
    assert docsite.choose_minutes(november, []) == [own]
    assert docsite.choose_minutes(Meeting(d, "p", [last, planning]), []) == []
    # the paper is the minutes of the meeting it records, found on the agenda it was put to
    october = Meeting(date(2026, 10, 6), "https://x.gov.uk/m/6-october", [])
    late = Document("copy attached", base + "261103-CM-Item-5-261006-Minutes-of-Council-Meeting-unconfirmed.pdf")
    assert docsite.choose_minutes(october, [Meeting(d, "p", [late, planning, own])]) == [late]
    # two documents of the same rank don't stop the choice: the first found is taken
    twice = [Document("Minutes 3 November 2026", base + "a.pdf"), Document("Minutes 3 November 2026", base + "b.pdf")]
    assert docsite.choose_minutes(Meeting(d, "p", twice), []) == twice[:1]


def test_minutes_of_the_last_meeting_are_the_meeting_befores():
    """Pendle (Jadu's older pages): "Item 3 - Minutes of last meeting" on October's agenda is July's minutes."""
    july, october = date(2026, 7, 16), date(2026, 10, 1)
    paper = Document("Item 3 - Minutes of last meeting", "https://x/download/meetings/id/1/item_3_-_minutes_of_last_meeting")
    later = Meeting(october, "https://x/meetings/meeting/2/council", [paper])
    assert docsite.choose_minutes(Meeting(july, "https://x/meetings/meeting/1/council", []), [later]) == [paper]
    assert docsite.choose_minutes(later, []) == []                       # never October's own
    # nor a paper that names another meeting without its year, though it is the only minutes on the agenda
    may = Document("Item 03 - Minutes of the 28th May Executive meeting", "https://x/download/meetings/id/3/item_03")
    assert docsite.choose_minutes(Meeting(date(2026, 6, 25), "p", [may]), []) == []
    # and not the meeting before the one before
    april = Meeting(date(2026, 4, 2), "p", [])
    assert docsite.choose_minutes(april, [Meeting(july, "p", []), later]) == []


DUNDEE_LIST = "https://www.dundeecity.gov.uk/minutes/meetings?in_cc=11&in_dat=2"
DUNDEE_MINUTE = ('<html><body><nav>Home Services</nav><main><nav aria-label="Breadcrumb"><a href="/">Home</a></nav>'
                 "<h1>Dundee City Council - 08/06/2026</h1><p>At a MEETING of the DUNDEE CITY COUNCIL held at Dundee on "
                 "8th June, 2026.</p><p>Present:-</p><p>Lord Provost Bill CAMPBELL</p><p>COUNCILLORS</p>"
                 "<p>Heather ANDERSON</p><p>I DECLARATION OF INTEREST</p><p>There were no declarations of interest.</p>"
                 + "<p>The Council agreed to note the report.</p>" * 8 + "</main></body></html>")


def test_a_meetings_own_page_is_read_as_its_minutes_where_the_council_writes_them_there():
    """Dundee: a list of dates for the committee, each linking to the minute written out on a page."""
    from councils.ingest import Result

    link = "https://www.dundeecity.gov.uk/minutes/fulltext?meeting_ref=8493"
    site = Pages({DUNDEE_LIST: '<main><a href="/minutes/fulltext?meeting_ref=8493">08/06/2026</a></main>',
                  link: DUNDEE_MINUTE})
    committee = docsite.Committee("S12000042", 1, "Dundee City Council", "pages", (DUNDEE_LIST,))
    listed = docsite.list_meetings(site, committee, date(2026, 1, 1), date(2026, 12, 31))
    assert [(m.date, m.url, m.documents) for m in listed] == [(date(2026, 6, 8), link, [])]
    assert listed[0].text.startswith("Dundee City Council - 08/06/2026\nAt a MEETING of the DUNDEE CITY COUNCIL")
    assert "Breadcrumb" not in listed[0].text and "Home" not in listed[0].text
    meeting, items, attendance = docsite._meeting(site, councils()["S12000042"], committee, "council", listed[0], [],
                                                  Result("S12000042"))
    assert (meeting["items_with_minutes"], meeting["minutes_gap"], meeting["minutes_document"]) == (1, "", "")
    assert [(i["title"], i["minutes_source"], i["url"]) for i in items] == [("Minutes", "html", link)]
    assert "There were no declarations of interest." in items[0]["minutes_text"]
    assert attendance == []                 # no list of the council's members is held here: no one is stored
    # a page with nothing on it yet is a meeting without minutes, as before
    empty = Meeting(date(2026, 11, 2), link, [], "Dundee City Council - 02/11/2026")
    meeting, items, _ = docsite._meeting(site, councils()["S12000042"], committee, "council", empty, [],
                                         Result("S12000042"))
    assert (meeting["items_with_minutes"], meeting["minutes_gap"], items) == (0, "no_document", [])


def test_three_more_councils_are_read_from_their_own_websites():
    for gss, layout, kinds in (("N09000004", "filtered", ["council", "policy"]),
                               ("S12000042", "pages", ["council", "policy", "policy"]),
                               ("E07000122", "filtered", ["council", "cabinet", "policy"])):
        c = councils()[gss]
        assert (c.system, c.modgov_status, c.is_authority) == ("docsite", "ok", False), gss
        own = docsite.sites()[gss]
        assert [x.layout for x in own] == [layout] * len(kinds)
        assert [committees.kind(x.title, gss) for x in own] == kinds


# Pages that list the minutes themselves: Newry, Mourne and Down, and Ards and North Down

def test_a_page_of_dated_minutes_documents_gives_a_meeting_for_each():
    """Newry, Mourne and Down: a page for the committee with each meeting's agenda, minutes and recording as files.
    The address writes its punctuation as codes, and the dates are written five ways."""
    base = "https://x.org/media/uploads/"
    names = ["council%5Fminutes%5F2026%2D06%2D01%2Epdf", "Council%5FMinutes%2D04%2D09%2D2023%281%29%2Epdf",
             "council%5Fminutes%5F06%5F07%5F2020%2Epdf", "council%5Fminutes%5F07042021%2Epdf",
             "council%5Fminutes%5F070621%2Epdf", "spr%5Fminutes%5F13%5Faugust%5F2020%2Epdf"]
    page = "<main>" + "".join(f'<a href="{base}{n}">Minutes</a>' for n in names) + \
        f'<a href="{base}council%5Fagenda%5F2026%5F11%5F02%2Epdf">Agenda</a>' \
        f'<a href="{base}council%5Fmeeting%5F2026%2D06%2D01%2Emp3">Audio</a>' \
        f'<a href="{base}council%5Fminutes%5F%5F0712%5F2020%2Epdf">Minutes</a></main>'
    meetings = docsite.parse_documents(page, "https://x.org/council")
    assert [m.date for m in meetings] == [date(2020, 7, 6), date(2020, 8, 13), date(2021, 4, 7), date(2021, 6, 7),
                                          date(2023, 9, 4), date(2026, 6, 1)]
    assert all(m.url == "https://x.org/council" and len(m.documents) == 1 for m in meetings)
    # each is its own meeting's minutes
    assert [docsite.choose_minutes(m, meetings[n + 1:]) for n, m in enumerate(meetings)] == \
        [m.documents for m in meetings]


def test_a_page_listing_several_committees_minutes_is_narrowed_by_the_documents_address():
    """Ards and North Down: a page for the year, every committee's minutes as Word documents; the file's name gives
    the committee ("C", "SpC" and "AM" are the council's) and the date."""
    media = "https://x.gov.uk/media/"
    page = ('<main><h2>Council</h2>'
            f'<a href="{media}3233/C-2024.01.31-MinutesPM/doc/fhC_2024.01.31_MinutesPM.docx?m=1">View 31 January '
            'Minutes ( Word doc, 81 KB ) (opens new window)</a>'
            f'<a href="{media}3443/AM-2024.06.05-MinutesPM/doc/4rAM_2024.06.05_MinutesPM.docx?m=1">View 5 June '
            'Minutes</a><h2>Corporate Services Committee</h2>'
            f'<a href="{media}3245/CS-2024.01.09-MinutesPM/doc/i1CS_2024.01.09_MinutesPM.docx?m=1">View 9 January '
            'Minutes</a>'
            f'<a href="{media}3257/CW-2024.01.10-MinutesPM/doc/j1CW_2024.01.10_MinutesPM.docx?m=1">View 10 January '
            'Minutes</a></main>')
    council = docsite.parse_documents(page, "https://x.gov.uk/Minutes-2024", r"/media/\d+/(?:C|SpC|AM)[-_ ]?20")
    assert [m.date for m in council] == [date(2024, 1, 31), date(2024, 6, 5)]
    services = docsite.parse_documents(page, "https://x.gov.uk/Minutes-2024", r"/media/\d+/(?:CS|SpCS)[-_ ]?20")
    assert [m.date for m in services] == [date(2024, 1, 9)]
    assert len(docsite.parse_documents(page, "https://x.gov.uk/Minutes-2024")) == 4


def test_a_link_whose_text_gives_a_files_size_is_a_document_wherever_it_leads():
    """Stafford: a page for the council year lists every committee's papers, each link to a page that redirects to
    the file ("/council-1-december-2026-minutes"), its text giving the file's kind and size."""
    page = ('<main><a href="/council-1-december-2026-agenda">Agenda - Council 1 December 2026 (pdf 732kb)</a>'
            '<a href="/council-1-december-2026-minutes">Minutes - Council 1 December 2026 (pdf 156kb)</a>'
            '<a href="/council-1-december-2026-recording">Recording - Council 1 December 2026</a>'
            '<a href="/cabinet-12-november-2026-minutes">Minutes - Cabinet 12 November 2026 (pdf 123 kb)</a>'
            '<a href="/council-appointments-18-may-2026-minutes">Minutes - Council (Appointments) 18 May 2026 '
            '(pdf 166kb)</a><a href="/council">Council</a></main>')
    base = "https://x.gov.uk/26-27-committee-meetings"
    docs = docsite.parse_meeting_page(page, base)
    assert [d.url for d in docs] == ["https://x.gov.uk/council-1-december-2026-agenda",
                                     "https://x.gov.uk/council-1-december-2026-minutes",
                                     "https://x.gov.uk/cabinet-12-november-2026-minutes",
                                     "https://x.gov.uk/council-appointments-18-may-2026-minutes"]
    assert docs[1].label == "Minutes - Council 1 December 2026"
    council = docsite.parse_documents(page, base, r"\.gov\.uk/council-")
    assert [(m.date, [d.url.rsplit("/", 1)[1] for d in m.documents]) for m in council] == [
        (date(2026, 5, 18), ["council-appointments-18-may-2026-minutes"]),
        (date(2026, 12, 1), ["council-1-december-2026-minutes"])]
    assert [m.date for m in docsite.parse_documents(page, base, r"\.gov\.uk/cabinet-")] == [date(2026, 11, 12)]


def _word(body: str) -> bytes:
    import io
    import zipfile

    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("word/document.xml", f'<?xml version="1.0"?><w:document {ns}><w:body>{body}</w:body></w:document>')
    return data.getvalue()


def test_minutes_published_as_word_documents_are_read():
    from councils.sources import documents

    p = lambda t: f"<w:p><w:r><w:t>{t}</w:t></w:r></w:p>"                     # noqa: E731
    cell = lambda *ts: "<w:tc>" + "".join(p(t) for t in ts) + "</w:tc>"         # noqa: E731
    roll = ("<w:tbl><w:tr>" + cell("In the Chair:") + cell("The Mayor (Councillor North)") + "</w:tr><w:tr>"
            + cell("Aldermen:") + cell("South", "West, J") + cell("East") + "</w:tr><w:tr>"
            + cell("Councillors:") + cell("Hall (Zoom 7.08pm)") + "</w:tr></w:tbl>")
    data = _word(p("A meeting of the Council was held on Wednesday 29 April 2026.") + roll
                 + p("Officers: Chief Executive (S Somebody)") + p("1. Prayer")
                 + p("The Mayor welcomed everyone to the meeting. " * 6))
    assert documents.is_word(data) and not documents.is_word(b"%PDF-1.7")
    text = documents.pdf_text(data)
    assert text.splitlines()[:4] == ["A meeting of the Council was held on Wednesday 29 April 2026.",
                                     "In the Chair: | The Mayor (Councillor North)",
                                     "Aldermen: | South", "West, J | East"]
    assert documents.docx_text(b"PK\x03\x04 not a document") == ""
    # the roll, written by rank in a table with a name to a line, gives the members; the officers aren't members,
    # and "East" alone could be either of two
    found = docsite.members_attending([text], MOLE_VALLEY, date(2026, 4, 29), _held(MEMBERS, 2026))
    assert sorted(name for name, _, attended in found if attended == "Present") == [
        "Councillor Ann North", "Councillor Bill South", "Councillor Carl Hall", "Councillor Jane West"]


def test_a_surname_then_an_initial_is_one_member_and_initials_first_are_not_run_together():
    names = lambda text: [a.name for a in docsite._plain_list(text)]             # noqa: E731
    assert names("Councillors: Hollywood, Irvine, S, Irvine, W, Kennedy") == ["Hollywood", "S Irvine", "W Irvine",
                                                                              "Kennedy"]
    assert names("Present: Councillors Brown, A Smith, B Jones") == ["Brown", "A Smith", "B Jones"]
    # the rank needs its colon to head a list: a sentence about councillors heads nothing
    assert names("Councillors Brown and Smith left the meeting.") == []


def test_a_roll_of_surnames_then_initials_a_member_to_a_line_is_read_whole():
    """Stafford: "Present (for all or part of the meeting):-", "Councillors:", then the whole council a member to a
    line, surname first ("Aspin K M"), then the officers."""
    names = lambda text: [a.name for a in docsite._plain_list(text)]             # noqa: E731
    roll = [f"Member{chr(65 + n // 26)}{chr(97 + n % 26)} {chr(65 + n % 26)} {chr(65 + (n + 3) % 26)}"
            for n in range(40)]
    text = ("Minutes of the Council Meeting\n\nPresent (for all or part of the meeting):-\n\nCouncillors:\n\n"
            + "\n".join(roll) + "\n\nOfficers in attendance:-\n\nT Clegg\n\nC20\n\nMinutes\n")
    found = names(text)
    assert len(found) == 40 and found[0] == "A D MemberAa" and found[-1] == "N Q MemberBn"
    assert names("Councillors: Jones E G R, Beatty F E, K M Aspin") == ["E G R Jones", "F E Beatty", "K M Aspin"]


def test_a_name_or_a_role_broken_across_two_lines_is_read_whole():
    """Amber Valley: "Councillors: A Burslem (Communities, Street Pride and Wellbeing), S Marshall-" then "Clarke
    (Housing and Climate Change) and E Sherman (Regulation and Community" then "Safety)."."""
    names = lambda text: [a.name for a in docsite._plain_list(text)]             # noqa: E731
    text = ("Present\nCouncillors:  A  Burslem  (Communities,  Street  Pride  and  Wellbeing),  S  Marshall-\n"
            "Clarke  (Housing  and  Climate  Change)  and  E  Sherman  (Regulation  and  Community\nSafety).\n\n"
            "In Attendance\nCouncillors: L D Cox and M G Jones.\n")
    assert names(text) == ["A Burslem", "S Marshall-Clarke", "E Sherman", "L D Cox", "M G Jones"]
    # "Councillors:" heads a list in the section it is in: those in attendance, or the apologies
    assert [(a.name, a.attendance) for a in docsite._plain_list(text)][3:] == [
        ("L D Cox", "In attendance"), ("M G Jones", "In attendance")]
    apologies = "Present:\nCouncillors: A Burslem and E Sherman.\nOfficers present: none\nApologies:\nCouncillors: L D Cox.\n"
    assert [(a.name, a.attendance) for a in docsite._plain_list(apologies)] == [
        ("A Burslem", "Present"), ("E Sherman", "Present"), ("L D Cox", "Apologies")]


def test_a_surname_that_is_a_title_is_kept_in_a_list_of_those_present():
    # "Alderman" and "Baillie" are surnames after a name, titles before one (docs/DECISIONS.md, 76): "G Alderman" lost
    # its surname and was matched to no member of the council's list
    names = lambda text: [a.name for a in docsite._plain_list(text)]             # noqa: E731
    assert names("Present: Councillors G Alderman, Alderman J Brook, Rhona Baillie") == [
        "G Alderman", "J Brook", "Rhona Baillie"]
    # and "Lord" (Pendle's Dorothy Lord), but not "the Lord Mayor"
    assert names("Present: The Lord Mayor (Councillor Ann North), Councillors D Lord and P Brook") == [
        "Ann North", "D Lord", "P Brook"]


def test_two_more_councils_are_read_from_pages_of_documents():
    for gss, kinds in (("N09000010", ["council", "policy"]), ("N09000011", ["council", "policy"])):
        c = councils()[gss]
        assert (c.system, c.modgov_status) == ("docsite", "ok"), gss
        own = docsite.sites()[gss]
        assert [x.layout for x in own] == ["documents"] * 2
        assert [committees.kind(x.title, gss) for x in own] == kinds
    assert [bool(x.match) for x in docsite.sites()["N09000011"]] == [True, True]
    assert all(not x.match for gss in ("N09000010", "S12000017") for x in docsite.sites()[gss])


# Suffolk County Council's committee minutes site, worked by its forms ("docsets")

SUFFOLK = "https://committeeminutes.suffolk.gov.uk/Default.aspx"
SUFFOLK_FORM = (
    '<html><body><form method="post" action="./Default.aspx">'
    '<input type="hidden" name="__VIEWSTATE" id="__VIEWSTATE" value="abc+/=" />'
    '<input type="hidden" name="__EVENTVALIDATION" id="__EVENTVALIDATION" value="xyz" />'
    '<select name="ctl00$MainContent$ddlCommittee"><option value=""></option>'
    '<option value="County Council">County Council</option><option value="The Cabinet ">The Cabinet </option></select>'
    '<select name="ctl00$MainContent$ddlMeetingDate"><option value=""></option><option value="After">After</option>'
    '</select><input name="ctl00$MainContent$txtDate" type="text" /><input name="ctl00$MainContent$txtIDSearch" '
    'type="text" /><select name="ctl00$MainContent$ddlDocType"><option value=""></option>'
    '<option value="Agenda">Agenda</option><option value="Minutes">Minutes</option></select>'
    '<input type="submit" name="ctl00$MainContent$btnSearch" value="Search" />'
    '<input type="submit" name="ctl00$MainContent$btnReset" value="Reset" /></form></body></html>')


def _suffolk_row(committee: str, title: str, kind: str, meeting: str) -> str:
    folder = meeting.replace("/", "-")
    cells = ['<input type="submit" name="g$ctl02$ctl00" value="Download" />', committee, "20260715", title, committee,
             "15/07/2026", title, title + ".pdf", kind, meeting, "pdf",
             f"/sites/committeeminutes/Documents/{folder}/{title}.pdf", title + ".pdf"]
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


SUFFOLK_HEAD = "<tr>" + "".join(f"<th><a href=\"javascript:__doPostBack('h{n}','')\">{h}</a></th>" for n, h in enumerate(
    ["Download File", "CommitteeHide", "Meeting DateHide", "TitleHide", "Committee", "Meeting Date", "Title", "File Name",
     "Document Type", "Meeting Title", "FileType", "ServerRelativeUrl", "ActualFileName"])) + "</tr>"
SUFFOLK_RESULTS = (
    '<html><body><table id="MainContent_docGrid">' + SUFFOLK_HEAD
    + _suffolk_row("County Council", "Confirmed Minutes of Council held 16 July 2026", "Minutes",
                   "(16/07/2026), County Council")
    + _suffolk_row("County Council", "Unconfirmed Minutes of Council held 16 July 2026", "Minutes",
                   "(16/07/2026), County Council")
    + _suffolk_row("County Council", "Confirmed Minutes - Extraordinary County Council - 12 January 2026", "Minutes",
                   "(12/01/2026), County Council, Extraordinary Meeting")
    + _suffolk_row("County Council", "Agenda - County Council - 16 July 2026", "Agenda", "(16/07/2026), County Council")
    + _suffolk_row("The Cabinet", "Confirmed Minutes of the Cabinet - 14 July 2026", "Minutes",
                   "(14/07/2026), The Cabinet")
    + "</table></body></html>")
SUFFOLK_MEETING = (
    '<html><body><form><input type="hidden" name="__VIEWSTATE" id="__VIEWSTATE" value="page" />'
    "<table><tr><td><a href=\"javascript:__doPostBack('ctl00$MainContent$DataGrid5$ctl02$ctl00','')\">Agenda - County "
    "Council - 16 July 2026</a></td></tr><tr><td><a href=\"javascript:__doPostBack('ctl00$MainContent$DataGrid3$ctl02"
    "$ctl00','')\">Confirmed Minutes of Council held 16 July 2026</a></td></tr></table></form></body></html>")


def test_the_search_form_is_filled_in_for_a_committees_minutes_as_the_form_writes_it():
    fields = docsite.docset_search(SUFFOLK_FORM, "County Council")
    assert fields == {"__VIEWSTATE": "abc+/=", "__EVENTVALIDATION": "xyz", "ctl00$MainContent$ddlCommittee":
                      "County Council", "ctl00$MainContent$ddlMeetingDate": "", "ctl00$MainContent$txtDate": "",
                      "ctl00$MainContent$txtIDSearch": "", "ctl00$MainContent$ddlDocType": "Minutes",
                      "ctl00$MainContent$btnSearch": "Search"}
    assert docsite.docset_search(SUFFOLK_FORM, "the cabinet")["ctl00$MainContent$ddlCommittee"] == "The Cabinet "
    assert docsite.docset_search(SUFFOLK_FORM, "Planning Committee") is None       # not a committee on the form
    by_title = docsite.docset_search(SUFFOLK_FORM, title="Cabinet")
    assert (by_title["ctl00$MainContent$txtIDSearch"], by_title["ctl00$MainContent$ddlCommittee"]) == ("Cabinet", "")
    assert docsite.docset_entry("County Council") == ("County Council", "", "County Council")
    assert docsite.docset_entry("title:Cabinet=The Cabinet") == ("", "Cabinet", "The Cabinet")


def test_each_row_of_minutes_the_search_finds_is_a_meetings_own():
    meetings = docsite.parse_docset_results(SUFFOLK_RESULTS, SUFFOLK, "County Council")
    assert [m.date for m in meetings] == [date(2026, 1, 12), date(2026, 7, 16)]
    july = meetings[1]
    assert july.url == ("https://committeeminutes.suffolk.gov.uk/DocSetPage.aspx?MeetingTitle="
                        "%2816-07-2026%29%2C%20County%20Council")
    assert [d.label for d in july.documents] == ["Confirmed Minutes of Council held 16 July 2026",
                                                 "Unconfirmed Minutes of Council held 16 July 2026"]
    assert july.documents[0].url == july.url + "#docset=Confirmed%20Minutes%20of%20Council%20held%2016%20July%202026"
    # The Cabinet's rows are kept only when asked for, and an agenda never
    assert [m.date for m in docsite.parse_docset_results(SUFFOLK_RESULTS, SUFFOLK, "The Cabinet")] == [date(2026, 7, 14)]
    assert len(docsite.parse_docset_results(SUFFOLK_RESULTS, SUFFOLK)) == 3


class Forms:
    """Suffolk's site: what it answers to each page asked for and each form posted."""

    def __init__(self):
        self.asked: list[tuple[str, dict | None]] = []

    def get(self, url: str, form: dict | None = None):
        from types import SimpleNamespace

        self.asked.append((url, form))
        if form is None:
            return SimpleNamespace(text=SUFFOLK_MEETING if "DocSetPage" in url else SUFFOLK_FORM, content=b"")
        if "DocSetPage" in url:
            return SimpleNamespace(text="", content=b"%PDF-1.6 the minutes")
        return SimpleNamespace(text=SUFFOLK_RESULTS, content=b"")


def test_the_site_is_read_by_posting_its_own_forms_and_each_answer_is_kept(tmp_path, monkeypatch):
    from councils.config import load_settings
    from councils.ingest import Result

    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    site = Forms()
    committee = docsite.Committee("E10000029", 1, "County Council", "docsets", (SUFFOLK,), "County Council")
    with docsite.Client(load_settings(), "E10000029") as client:
        monkeypatch.setattr(client, "_get", site.get)
        listed = docsite.list_meetings(client, committee, date(2018, 5, 1), date(2026, 12, 31))
        assert [m.date for m in listed] == [date(2026, 1, 12), date(2026, 7, 16)]
        # the form was asked for, then posted with the committee and the kind of document, and nothing else chosen
        assert [u for u, _ in site.asked] == [SUFFOLK, SUFFOLK]
        assert site.asked[1][1]["ctl00$MainContent$ddlCommittee"] == "County Council"
        docsite.list_meetings(client, committee, date(2018, 5, 1), date(2026, 12, 31))
        assert len(site.asked) == 2                              # the answer is kept for the day
        # the confirmed minutes are the meeting's, fetched by posting the meeting's page for that document
        monkeypatch.setattr(docsite.documents, "minutes_text", lambda s, data, text_of=None: (
            "MINUTES of the County Council. " * 20, "document"))
        meeting, items, _ = docsite._meeting(client, councils()["E10000029"], committee, "council", listed[1], [],
                                             Result("E10000029"))
        page, form = site.asked[-1]
        assert page == listed[1].url and form["__EVENTTARGET"] == "ctl00$MainContent$DataGrid3$ctl02$ctl00"
        assert form["__VIEWSTATE"] == "page" and len(site.asked) == 4
        assert meeting["items_with_minutes"] == 1 and items[0]["url"].startswith(listed[1].url + "#docset=Confirmed")
        # a document the meeting's page doesn't have is a failure of that meeting, not a wrong document
        missing = listed[1].url + "#docset=Something%20else"
        try:
            client.document(missing)
        except docsite.SiteError as e:
            assert "no document called 'Something else'" in str(e)
        else:
            raise AssertionError("a document not on the page was fetched")


def test_suffolk_county_council_is_set_up():
    c = councils()["E10000029"]
    assert (c.system, c.modgov_status) == ("docsite", "ok")
    own = docsite.sites()["E10000029"]
    assert [(x.title, x.layout, committees.kind(x.title, "E10000029")) for x in own] == [
        ("County Council", "docsets", "council"), ("Cabinet", "docsets", "cabinet")]
    assert [docsite.docset_entry(e) for e in own[1].match.split("|")] == [("", "Cabinet", "The Cabinet")]


# Amber Valley's committee documents service ("feeds")

FEEDS = "https://info.x.gov.uk/WebServices/Feeds/DemocracyJSON.asmx"
FEEDS_PAGE = "https://www.x.gov.uk/council/committees-and-meetings/committee-documents"
FEEDS_MEETINGS = (
    '[{"meetingRef":"2504","committeeRef":"CNL","committeeName":"Full Council","meetingDate":"2026-11-25T00:00:00"},'
    '{"meetingRef":"2503","committeeRef":"CNL","committeeName":"Full Council","meetingDate":"2026-09-23T00:00:00"},'
    '{"meetingRef":"2490","committeeRef":"CNL","committeeName":"Full Council","meetingDate":"2025-07-16T00:00:00"},'
    '{"meetingRef":"","committeeRef":"CNL","meetingDate":"2026-10-01T00:00:00"}]')


def _feeds_doc(doc_id: int, number: str, title: str, confidential: bool = False) -> str:
    import json

    return json.dumps({"docId": str(doc_id), "docAgendaNum": number, "documentTitle": title, "fileSize": "1000",
                       "fileName": title + ".pdf", "confidential": confidential, "committeeRef": "CNL"})


FEEDS_DOCS = {
    "2503": "[" + ",".join([
        _feeds_doc(830, "0 Minutes", "Minutes of the Full Council meeting held on 23 September 2026 (to be confirmed "
                                     "at the next Full Council meeting, scheduled for 25 November 2026)"),
        _feeds_doc(776, "00 Agenda & Reports Pack", "Agenda and Reports for the Full Council meeting - 23 September "
                                                    "2026 (all in one document)"),
        _feeds_doc(779, "02 Item 7", "Agenda Item No 7 - Minutes of the Full Council meeting held on 15 July 2026"),
        _feeds_doc(790, "13 Item 12", "Agenda Item No 12 - Exempt report", confidential=True)]) + "]",
    "2504": '{"d": [' + _feeds_doc(900, "01 Agenda", "Agenda for the Full Council meeting - 25 November 2026") + "]}",
}


def test_the_service_answers_meetings_and_documents_in_json():
    assert docsite.feeds_meetings(FEEDS_MEETINGS) == [
        (date(2025, 7, 16), "2490"), (date(2026, 9, 23), "2503"), (date(2026, 11, 25), "2504")]
    docs = docsite.feeds_documents(FEEDS_DOCS["2503"], FEEDS, "CNL")
    assert [d.url for d in docs][:1] == [f"{FEEDS}/StreamCommitteeDoc?docId=830&committeeRef=CNL#feeds"]
    assert len(docs) == 3                                    # the confidential report isn't listed
    assert [d.label for d in docsite.feeds_documents(FEEDS_DOCS["2504"], FEEDS, "CNL")] == [
        "Agenda for the Full Council meeting - 25 November 2026"]
    # a document is fetched by posting the fields of the site's own form, with no one signed in
    assert docsite.feeds_form(docs[0].url) == (f"{FEEDS}/StreamCommitteeDoc", {
        "docId": "830", "uniqueToken": "", "authUserName": "", "committeeRef": "CNL"})


class Service:
    """Amber Valley's service: what each operation answers to the fields posted."""

    def __init__(self):
        self.asked: list[tuple[str, dict | None]] = []

    def get(self, url: str, form: dict | None = None):
        from types import SimpleNamespace

        self.asked.append((url, form))
        if url.endswith("/GetMeetingsByCommitteeRef"):
            return SimpleNamespace(text=FEEDS_MEETINGS, content=b"")
        if url.endswith("/GetCommitteeDocs"):
            return SimpleNamespace(text=FEEDS_DOCS[form["meetingRef"]], content=b"")
        return SimpleNamespace(text="", content=b"%PDF-1.7 the minutes")


def test_the_service_is_read_by_posting_its_own_operations_and_each_answer_is_kept(tmp_path, monkeypatch):
    from councils.config import load_settings
    from councils.ingest import Result

    monkeypatch.setenv("COUNCILS_DATA_DIR", str(tmp_path))
    site = Service()
    committee = docsite.Committee("E07000032", 1, "Full Council", "feeds", (FEEDS, FEEDS_PAGE), "CNL")
    with docsite.Client(load_settings(), "E07000032") as client:
        monkeypatch.setattr(client, "_get", site.get)
        listed = docsite.list_meetings(client, committee, date(2026, 1, 1), date(2026, 12, 31))
        assert [m.date for m in listed] == [date(2026, 9, 23), date(2026, 11, 25)]
        assert listed[0].url == f"{FEEDS_PAGE}?CommitteeRef=CNL&MeetingRef=2503"
        # the committee's meetings, then each meeting's documents in the window: only the fields the site sends
        assert site.asked == [
            (f"{FEEDS}/GetMeetingsByCommitteeRef", {"committeeRef": "CNL", "sortOrder": "DESC"}),
            (f"{FEEDS}/GetCommitteeDocs", {"meetingRef": "2503", "publicOnly": "false"}),
            (f"{FEEDS}/GetCommitteeDocs", {"meetingRef": "2504", "publicOnly": "false"})]
        docsite.list_meetings(client, committee, date(2026, 1, 1), date(2026, 12, 31))
        assert len(site.asked) == 3                              # the answers are kept for the day
        # the meeting's own minutes, not the last meeting's put to it as an item
        assert [d.url for d in docsite.choose_minutes(listed[0], listed[1:])] == [
            f"{FEEDS}/StreamCommitteeDoc?docId=830&committeeRef=CNL#feeds"]
        monkeypatch.setattr(docsite.documents, "minutes_text", lambda s, data, text_of=None: (
            "MINUTES of the Full Council. " * 20, "document"))
        meeting, items, _ = docsite._meeting(client, councils()["E07000032"], committee, "council", listed[0],
                                             listed[1:], Result("E07000032"))
        assert site.asked[-1] == (f"{FEEDS}/StreamCommitteeDoc", {
            "docId": "830", "uniqueToken": "", "authUserName": "", "committeeRef": "CNL"})
        assert meeting["items_with_minutes"] == 1 and meeting["url"] == listed[0].url


def test_an_extraordinary_meetings_minutes_held_the_same_day_are_kept_with_the_ordinary_meetings():
    """Stafford held an ordinary and an extraordinary council on 14 April 2026, each with its own minutes."""
    page = ('<main><a href="/council-14-april-2026-minutes">Minutes - Council 14 April 2026 (pdf 136kb)</a>'
            '<a href="/council-extraordinary-14-ampril-2026-minutes">Minutes - Extraordinary Council 14 April 2026 '
            '(pdf 110kb)</a></main>')
    [meeting] = docsite.parse_documents(page, "https://x.gov.uk/25-26-committee-meetings", r"\.gov\.uk/council-")
    assert [d.url.rsplit("/", 1)[1] for d in docsite.choose_minutes(meeting, [])] == [
        "council-14-april-2026-minutes", "council-extraordinary-14-ampril-2026-minutes"]
    # two copies of one meeting's minutes are still one: the approved before the draft
    twice = Meeting(date(2026, 4, 14), "p", [Document("Draft minutes 14 April 2026", "https://x/a.pdf"),
                                             Document("Approved minutes 14 April 2026", "https://x/b.pdf")])
    assert docsite.choose_minutes(twice, []) == [twice.documents[1]]
