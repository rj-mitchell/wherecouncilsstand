"""East Lothian's attendance lists (sources/docsite.py): "Committee Members Present:", "Cabinet Members Present:",
"Other Councillors Present:", "Council Officials Present:", and the Convener, who is the chair. The names are made
up."""

from datetime import date

from councils.reference import lists
from councils.registry import councils
from councils.sources import docsite

GSS = "S12000010"
NAMES = ["Ann North", "Bill South", "Carl Hall", "Jane West", "Ruth Gale"]


def _held() -> lists.Lists:
    return lists.Lists({2026: {lists.council_key(councils()[GSS].name):
                               [lists.Listed(n, "IND", "Independent / Other") for n in NAMES]}})


COUNCIL = """East Lothian Council – 27/10/26

MINUTES OF THE MEETING OF
EAST LOTHIAN COUNCIL

TUESDAY 27 OCTOBER 2026

Committee Members Present:
Councillor A North
Councillor B South (R)

Councillor C Hall (Provost and Convener)

Council Officials Present:
Mr J West, Chief Executive
Ms R Gale, Head of Housing

Clerk:
Mrs P Lane (Clerk)

(R) = remote attendee

Apologies:
Councillor J West

Declarations of Interest:
None
"""

CABINET = """Cabinet – 8/9/26

MINUTES OF THE MEETING OF
THE CABINET

Cabinet Members Present:
Councillor A North (Convener)
Councillor B South

Other Councillors Present:
Councillor R Gale (R)

Council Officials Present:
Mr C Hall, Head of Infrastructure

Apologies:
Councillor J West

Declarations of Interest:
None
"""


def test_committee_members_present_with_officials_left_out():
    got = {n: (role, att) for n, role, att in docsite.members_attending([COUNCIL], GSS, date(2026, 10, 27), _held())}
    assert got == {"Councillor Ann North": ("", "Present"), "Councillor Bill South": ("", "Present"),
                   "Councillor Carl Hall": ("Chair", "Present"), "Councillor Jane West": ("", "Apologies")}


def test_cabinet_members_and_other_councillors_present():
    got = {n: (role, att) for n, role, att in docsite.members_attending([CABINET], GSS, date(2026, 9, 8), _held())}
    assert got == {"Councillor Ann North": ("Chair", "Present"), "Councillor Bill South": ("", "Present"),
                   "Councillor Ruth Gale": ("", "In attendance"), "Councillor Jane West": ("", "Apologies")}
