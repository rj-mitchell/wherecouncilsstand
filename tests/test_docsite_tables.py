"""The reader for councils' own websites (sources/docsite.py): documents whose addresses go on past the file's name
(Kentico, Liferay), meetings listed in a table's rows (Liferay, GOSS), and dates no meeting could have. Small pages
written by hand, laid out as Antrim and Newtownabbey's, Lisburn and Castlereagh's and Mid and East Antrim's were on
15 December 2026."""

from datetime import date

from councils.sources import docsite


def test_a_files_name_is_found_where_the_address_goes_on_past_it():
    kentico = "https://x.gov.uk/getmedia/311e1a58/01-Redacted-Minutes-Full-Council-26-January-2026.pdf.aspx"
    attached = "https://x.gov.uk/getattachment/Council/2025-(1)/02-Draft-Minutes-Council-23-February-2026.pdf.aspx?lang=en"
    liferay = "https://x.gov.uk/documents/20121/0/MM+27+10+2026++Ratified+Minutes.pdf/aa387b76-d038?t=1795775778442"
    assert all(docsite.is_document(u) for u in (kentico, attached, liferay))
    assert not docsite.is_document("https://x.gov.uk/w/full-council-2026-10-27")
    assert docsite.file_name(kentico) == "01-Redacted-Minutes-Full-Council-26-January-2026.pdf"
    assert docsite.file_name(liferay) == "MM+27+10+2026++Ratified+Minutes.pdf"
    assert docsite.document_dates("Minutes", kentico) == {date(2026, 1, 26)}
    assert docsite.document_dates("Minutes", attached) == {date(2026, 2, 23)}
    assert docsite.document_dates("Minutes (PDF)", liferay) == {date(2026, 10, 27)}
    assert docsite.is_minutes(docsite.Document("Minutes (PDF)", liferay))


def test_a_year_no_meeting_could_have_is_not_a_date():
    # GOSS puts two characters before a file's name, which can run into its date: "25" before "15.06.26"
    url = "https://x.gov.uk/media/937/15.06.26-CRPG-Mins/pdf/2515.06.26_CRPG_Mins.pdf?m=1"
    assert docsite.document_dates("Minutes", url) == set()


LISTING = """<main><table><tbody>
<tr><td><a href="https://x.gov.uk/w/full-council-2026-10-27">Full Council</a></td>
    <td>Tuesday, 27 October 2026</td><td>7:00 PM</td></tr>
<tr><td><a href="https://x.gov.uk/w/corporate-services-committee-1">Corporate Services Committee</a></td>
    <td>Wednesday, 14 October 2026</td><td>6:00 PM</td></tr>
<tr><td><a href="https://x.gov.uk/w/special-meeting-of-council-2026-10-06">Full Council (special)</a></td>
    <td>Tuesday, 6 October 2026</td><td>8:00 PM</td></tr>
<tr><td><a href="https://x.gov.uk/w/annual-meeting-2026">Annual Meeting</a></td>
    <td>Friday, 5 June 2026</td><td>7:00 PM</td></tr>
<tr><td><a href="https://x.gov.uk/w/planning-committee-2026-10-05">Planning Committee</a></td>
    <td>Monday, 5 October 2026</td><td>10:00 AM</td></tr>
</tbody></table>
<a href="/meetings/previous-meetings?delta=60&amp;start=2">Page 2</a>
<a href="/meetings/previous-meetings?delta=20">20 Entries per Page</a></main>"""


def test_a_meeting_listed_in_a_tables_row_takes_the_rows_date_and_the_pager_by_start_is_followed():
    """Lisburn and Castlereagh (Liferay): every committee's meetings in one paged table, the name linked and the date
    beside it; ``match`` takes meetings of several names for one committee."""
    url = "https://x.gov.uk/meetings/previous-meetings?delta=60"
    council, more = docsite.parse_listing(LISTING, url, "Full Council", match=r"^(?:Full Council|Annual Meeting)\b")
    assert council == [(date(2026, 10, 27), "https://x.gov.uk/w/full-council-2026-10-27"),
                       (date(2026, 10, 6), "https://x.gov.uk/w/special-meeting-of-council-2026-10-06"),
                       (date(2026, 6, 5), "https://x.gov.uk/w/annual-meeting-2026")]
    assert more == ["https://x.gov.uk/meetings/previous-meetings?delta=60&start=2"]
    services, _ = docsite.parse_listing(LISTING, url, "Corporate Services Committee")
    assert services == [(date(2026, 10, 14), "https://x.gov.uk/w/corporate-services-committee-1")]


TABLE = """<main><table><thead><tr><th>Date</th><th>Meeting Name</th><th>Time</th><th>Documentation</th></tr></thead>
<tbody>
<tr><td>23 November 2026</td><td><strong>Full Council</strong></td><td>18:30</td>
    <td><a href="/media/995/pack/pdf/8fMeeting-pack-Council-23-11-2026.pdf?m=1">Meeting pack (PDF, 3 MB)</a></td></tr>
<tr><td>19 October 2026</td><td><strong>Corporate Resources, Policy &amp; Governance</strong></td><td>18:30</td>
    <td><a href="/media/1001/pack/pdf/36Agenda_and_Pack_-__CRPG.pdf?m=1">Meeting pack (PDF, 5 MB)</a>
        <a href="/media/1002/CRPG-minutes-19.10.26/pdf/4610-26_CRPG_mins.pdf?m=1">Minutes (PDF, 136 KB)</a></td></tr>
<tr><td>12 October 2026</td><td><strong>Full Council</strong></td><td>18:30</td>
    <td><a href="/media/1005/pack/pdf/6jmeeting-pack-Council-12-10-2026.pdf?m=1">Meeting pack (PDF, 13 MB)</a>
        <a href="/media/1006/10-26-Full-Council-Mins/pdf/6a10-26_Full_Council_Mins.pdf?m=1">Minutes (PDF, 214 KB)</a>
        <a class="audio" href="https://x.public-i.tv/core/portal/webcast_interactive/1">Audio recording</a></td></tr>
<tr><td>14 January 2026</td><td><strong>Full Council (reconvened)</strong></td><td>18:30</td>
    <td><a href="/media/700/Mins/pdf/2414-01-26_Reconvened_Full_Council_Mins.pdf?m=1">Minutes (PDF, 90 KB)</a></td></tr>
<tr><td>1 June 2026</td><td><strong>Annual Meeting</strong></td><td>18:30</td>
    <td><a href="/media/800/AM-mins/pdf/8401-06-26_AM_minutes_1.pdf?m=1">Minutes (PDF, 207 KB)</a></td></tr>
<tr><td>13 October 2026</td><td><strong>Planning</strong></td><td>10:00</td>
    <td><a href="/media/900/Planning-Mins/pdf/9f13.10.26_Planning_Mins.pdf?m=1">Minutes (PDF, 200 KB)</a></td></tr>
</tbody></table></main>"""


def test_a_table_of_every_committees_meetings_gives_each_of_the_committees_rows_with_its_documents():
    """Mid and East Antrim (GOSS): one table, a row for each meeting with its date, its name and its papers; the
    minutes in a meeting's row are its own, though their file names give no date or a wrong one."""
    page = "https://x.gov.uk/Past-Meetings"
    council = docsite.parse_table(TABLE, page, "Full Council", r"^(?:Full Council|Annual Meeting)\b")
    assert [m.date for m in council] == [date(2026, 1, 14), date(2026, 6, 1), date(2026, 10, 12), date(2026, 11, 23)]
    assert all(m.url == page for m in council)
    assert [len(m.documents) for m in council] == [1, 1, 2, 1]          # the audio recording isn't a document
    assert [[d.label for d in docsite.choose_minutes(m, [])] for m in council] == [
        ["Minutes"], ["Minutes"], ["Minutes"], []]
    policy = docsite.parse_table(TABLE, page, "Corporate Resources, Policy and Governance Committee",
                                 "^Corporate Resources, Policy")
    assert [(m.date, [d.label for d in docsite.choose_minutes(m, [])]) for m in policy] == [
        (date(2026, 10, 19), ["Minutes"])]
    # without ``match``, a row is the committee's where a cell names it
    assert [m.date for m in docsite.parse_table(TABLE, page, "Planning")] == [date(2026, 10, 13)]
