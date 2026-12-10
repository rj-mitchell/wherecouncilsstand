# Checking the hidden votes after the parser fixes of 8 December 2026

After the fixes (docs/DECISIONS.md, 68 to 73) were deployed and every council was read again,
`scripts/compare_votes.py --hidden` gave 185 of the 321 hidden votes as changed. This note says which of them
`deploy/unhide-2026-12-08.sh` shows again (149), which stay hidden and why (36), and which live votes were found
wrong on the way (37, hidden by `deploy/hide-2026-12-08b.sh`).

How they were checked: each council's minutes were fetched again on a development machine the way the app fetches
them (the app's user agent, at most one request a second) and read with the current parser (`ingest.load`, then
`extract.run`). The new sides were compared name by name with the minutes, with the counts the minutes print, with
the result they declare, and with the server's new reading in the comparison's lists. Where a site refused, the vote
was left for the owner. Where the live site still shows a vote, its page (`/api/votes/<id>`) was read.

## Shown again (149)

| Group | Shown again | How it was checked |
|---|---|---|
| Durham, "who spoke read as who voted" | 1 of 1 | 43 for, 30 against, 1 abstaining, as printed; no result, since the amendment became the substantive motion |
| Dundee, "declining to vote" | 10 of 10 | Every side and printed count matches; results are "motion carried" or none |
| Portsmouth, hidden as partial | 6 of 6 | Both sides now read; counts match the minutes |
| Renfrewshire | 50 of 53 | Every vote: sides equal the lists, sizes equal the printed "N members having voted for ...", result as declared |
| Same member twice, only matches changed, read again | 61 of 67 | No member twice on a side; counts as printed or the table's totals; each new match against the member list |
| Same member twice, only matches changed, minutes not readable here | 21 of 32 | On the parser's rule (below), plus the comparison: each moved name now goes to the member who has it elsewhere |

The rule behind the last group: since decision 68, a vote read from the text of the minutes is left out whenever
one member would be on a side twice (`votes.refusal`, K2), and within one vote a member goes to the name that fits
best (`_one_name_each`, K3). So a text vote that is still published cannot carry the duplicate it was hidden for.
The rule does not cover votes read from a table: `refusal` returns at once for a table excerpt, and
`parse_tables` checks only the same written name twice and the totals. One table vote still has a member three times
on one side (Guildford, below). So votes from tables were shown again only where they were read again and checked.

## Left hidden (36)

### Names moved, and wrong (5)

- **E08000003:5335:19919:0** (Manchester, 15 July 2026, mgAi.aspx?ID=19919). The minutes give the abstainers as
  "Astley, Fisher, Hodgkiss Lane, McCullough and Power"; the parser reads five and leaves out Power.
- **E08000003:5335:19920:0** (Manchester, the same meeting, ID=19920). Abstainers "Asanga-Rae, Nunney and Steven";
  Steven is left out.
- **S12000038:5961:11:0** (Renfrewshire, budget, 26 February 2026). The minutes give 11 for the amendment, 23 for
  the motion and 7 abstaining. The parser reads the motion's side as one name, "Schools Advice Support", from the
  text of the budget, and has no abstainers.
- **S12000038:5355:13:0** (Renfrewshire, 9 May 2024, the motion on Palestine). The minutes name 13 abstainers
  (Ann-Dowling, Clark, Davidson, ... Smith). The parser reads one abstainer, "That the United Kingdom", from
  "That the United Kingdom abstained on this vote" in the motion's text.
- **S12000038:4122:6:0** (Renfrewshire, 24 June 2021). "The following member abstained: Councillor McCartin 19
  members having voted ..." has no full stop after the name; the parser reads no abstainer (the minutes print one).

### Names moved, minutes not readable here (14)

- Canterbury (E07000106), 8: 13839:89922:0, 13837:89852:0, 13837:89686:0, 13837:89505:0, 13837:89495:0,
  13837:88882:0, 13837:87204:0, 13634:87737:0. The site reset the connection on each try.
- East Hertfordshire (E07000242), 1: 4040:28613:0. Connection reset.
- East Lindsey (E07000137), 2: 7056:37325:0, 7056:37324:0. The site's certificate could not be verified from here.
- Stevenage (E07000243), 1: 5741:17628:0. The site could not be reached (502).
- Edinburgh (S12000036), 2: 6471:minutes:1, 6416:minutes:2. The minutes documents (mgConvert2PDF) are refused
  with 403.

### Only matches changed, and wrong (6)

The duplicate is gone from each, but each has an older error the minutes show.

- **E07000209:1264:10456:1** (Guildford, 5 April 2022, a table). Names are split ("Diana", "Jones",
  "Walsh  Fiona White", "The Deputy"), and member 146 is on the abstain side three times.
- **E07000093:2944:5303:0** (Test Valley, 1 September 2021, a table). The column headings "For", "Against" and
  "Abstained" are read as names.
- **E07000172:3978:13889:1** and **E07000172:3954:11234:0** (Broxtowe, 6 March 2024 and 17 May 2023). One
  councillor's name is read as three: "A W", "G A" and "Stockwell".
- **N09000004:1-20210504:minutes:0** (Causeway Coast and Glens, 4 May 2021). "Development Committee" is read as
  an abstainer.
- **E09000026:8436:84957:0** (Redbridge, 22 September 2022). The minutes' list is garbled: "... Warraich, Guy and
  N. ZammettG. Williams and N. Zammett". The parser reads both "N. ZammettG" and "N. Zammett", so Councillor
  Zammett is counted twice; it also reads "The Mayor" and "CouncillorThavathuray Jeyaranjan" as two people, where
  the minutes mean one. The count of 60 for is not one the minutes print.

### Only matches changed, minutes not readable here, and not covered by the rule (11)

- **E07000175:238:1990:0** (Newark and Sherwood, 7 March 2019). The site reset the connection, and the council's
  named votes are tables, which the rule doesn't cover.
- Edinburgh (S12000036), 10: 6523:minutes:2, :3, :4, :5, :9, :11; 6416:minutes:0, :3, :4, :6. The minutes
  documents are refused (403). The rule would cover them, but one new Edinburgh vote read from its page
  (6471:minutes:4, below) leaves out an abstainer the minutes name, so they wait for the minutes. In each, "Frank
  Ross" is now unmatched (the old match, member 142, is also Neil Ross's).

## Live votes found wrong (37), hidden by deploy/hide-2026-12-08b.sh

- **Nuneaton and Bedworth (E07000219), 16.** The minutes are PDFs with the page number printed in the text. A
  name next to it is left out: "J. - 73 - Jackson" (1-20210421:minutes:5, 29 for where the minutes name 30),
  "P. - 72 - Elliott" (1-20210421:minutes:3), "S. - 76 - Harbison" (1-20221214:minutes:0), "J. Addendum - Council
  - 17th April 202414 - 74 - Gutteridge" (1-20240221:minutes:0, 21 against where the minutes name 22), "J. - 91 -
  Hartshorn" (1-20250219:minutes:5), and the last name before the number: "C. Watkins - 71 - AGAINST"
  (1-20210421:minutes:1), "K. Wilson - 58 - AGAINST" (1-20211201:minutes:0, 29 for where the minutes name 30),
  "Wilson - 8 - AGAINST" (1-20200715:minutes:0), "K. Wilson - 61 - ABSTENTIONS" (1-20241211:minutes:0), "K. Wilson
  - 92 - AGAINST" (1-20250219:minutes:6), "M. Wright - 24 - ABSTENTIONS" (1-20260701:minutes:0). Two names with no
  comma are read as one: "T. Venson C. Watkins" (1-20250219:minutes:3, 1-20260225:minutes:1, and
  1-20260225:minutes:2, which also loses "M. Wright - 88 -"), "R. Smith T. Venson" (1-20241004:minutes:3). In
  1-20230913:minutes:0 the heading is misspelt, "K. Wilson ASTENTIONS: J. Sheppard", and both names are lost. Every
  Nuneaton vote was read again; these are all the ones these two patterns affect.
- **Portsmouth (E06000044), 17 May 2022, 7: 4636:19122:0, :3, :5, :7, :9, :12, :15.** Votes between two
  nominees for a chair ("The following members voted in favour of Councillor Gemma New Councillor Yinka Adeniran
  ... The following members voted in favour of Councillor Simpson. ..."). The parser reads only the nominee's name
  as voting for (:7 also has 21 abstainers who in fact voted for the other nominee). :9, :12 and :15 are new; the
  others were live before.
- **Elections decided on the casting vote, 3.** E06000046:1607:6560:0 (Isle of Wight, 20 September 2023) and
  E06000046:2068:10681:0 (21 May 2025): the election of the Leader, a tie decided by the chair. The site shows one
  "for", Jordan, from "the Chairman voted for Councillor Jordan", and an abstainer "K Love As" (and "D Maclean As"),
  from "Councillor K Love As the vote was tied". E10000011:6347:40942:0 (East Sussex, 21 May 2026): the same, with
  "Woolley" from "the Chairman exercised his casting vote in favour of Councillor Woolley". All three are new.
- **Fareham (E07000087), 3: 3950:20059:0 (new), 3847:17914:0, 3569:14515:0.** The budget vote's list, in brackets,
  "( I Bastable, Mrs S Bayford, ... S D T Woodward", is read as a single name and now matched to member 151
  (Seán Woodward).
- **Portsmouth, 3.** E06000044:5327:24099:0 and :1 (15 October 2024): "Councillor Jason Fazackarley, Lord Mayor"
  is read as two abstainers, Fazackarley and an unmatched "Lord Mayor" (2 where the minutes give 1).
  E06000044:5848:27074:0 (new): "... Councillor Joe Standen Councillor Benedict Swann No members voted against"
  loses Swann (24 for; the minutes name 25).
- **An abstainer left out, 3.** E10000034:3152:9645:1 (Worcestershire, 13 February 2020): "Those abstaining were
  Prof J W Raine (1)"; the site has none. E07000045:3652:13633:0 (Teignbridge, 23 October 2025, new):
  "ABSTENTIONS: Councillors Clarance, Radford – 2"; the site has Clarance only. S12000036:6471:minutes:4
  (Edinburgh, 15 December 2022, new): "Abstentions: Councillor Frank Ross"; the site has none (32 and 30 are right).
- **Renfrewshire, 2.** S12000038:4484:14:0 (new): the minutes give 20 for the amendment and 23 for the motion;
  the motion's side is read as "Bursaries", "Personnel Appeals" and "the Personnel Appeals". S12000038:6537:7:0
  (new): shown as "motion carried", but the minutes say "neither the motion nor amendment received the required
  two-thirds majority and both fell".

## Samples of the live votes

**New votes, 20.** Renfrewshire 2218:41:0, 2722:24:0, 4118:36:0, 5352:21:1, 6341:14:0; Portsmouth 5375:25743:2;
Monmouthshire W06000021:5743:18438:0 (a table: 21 and 21, the chair's casting vote, no result shown); St Albans
E07000240:9992:35141:5; Nuneaton 1-20210421:minutes:6; Plymouth E06000026:10533:108911:1; Cheshire East
E06000049:10286:76802:0 and :1; Canterbury E07000106:13419:83929:0, 13109:82628:0, 13627:86836:0; East Herts
E07000242:5733:34399:0, 3917:26916:0: right. Wrong: Portsmouth 4636:19122:12, 5848:27074:0; Edinburgh
6471:minutes:4 (above). All 96 new Renfrewshire votes were then checked against the printed counts: 94 agree; the
other two are above. A search of all 416 new votes for a side of one name found the Portsmouth, Isle of Wight,
East Sussex and Fareham votes above.

**Result flips, 18 of the 72.** In 37 of the 72 the new result disagrees with the counts, and the site shows no
result (`titles.outcome`); those checked are misreads, mostly the "lost" of an earlier amendment taken for the
vote's result: Darlington E06000005:2882:13172:0, Bracknell Forest E06000036:11482:99929:0, Portsmouth
E06000044:5327:24099:0 and :1, Wychavon E07000238:5468:42609:3, Rochdale E08000005:5454:34870:0, Westminster
E09000033:6709:23104:1 (adopted 27 to 26), Cardiff W06000015:8515:35424:1, Kent E10000016:8193:minutes:5, Central
Bedfordshire E06000056:5621:46765:0. Nothing wrong is shown, but a right "carried" became no result. The rest agree
with the counts and the minutes: St Albans E07000240:9992:35141:1, Pembrokeshire W06000009:5882:46109:1, Pendle
E07000122:1-20190226:minutes:1, Nuneaton E07000219:1-20210421:minutes:5, Worcestershire E10000034:3152:9645:1,
North Tyneside E08000022:978:6367:1, Kingston E09000021:10318:52942:0, Falkirk S12000014:3490:19969:1. The
Nuneaton and Worcestershire votes have the other errors above.

## For the owner

- **Sites that refused** (2026-12-08): Canterbury, East Herts, Bath and North East Somerset, Welwyn Hatfield,
  Newark and Flintshire reset the connection; Plymouth's and East Lindsey's certificates could not be verified;
  Stevenage was unreachable (502); Cheshire East (GetMeeting) and Cheshire West (GetCommittees) answered 403;
  Edinburgh refused its minutes documents (403); Knowsley's GetCommittees answered 500; Bury's and Hounslow's web
  services no longer give the minutes of the meetings concerned (Bury 2381, Hounslow 12574).
- **Matching since decision 68.** "MA" is no longer taken off a name, so councillors listed with letters after
  their names ("Stephen Sowerby MA", "Melvin Cohen LLB", "Dean Cohen BSc (Hons)": Barnet) are now unmatched. So are
  "CouncillorThavathuray Jeyaranjan" (Redbridge) and Katherine-Ann Morrill-Ashford (Wigan, where the list has a
  shorter first name). Nothing is matched wrongly; the parties' counts lose a few names.
- **Not checked, and worth a look.** Live votes, unchanged by the fixes, with one name on a side and nearly
  nothing on the others, as in the elections above: E10000031:4055:13524:0, E08000022:1879:13395:0,
  E07000139:7410:minutes:0, E07000139:7757:67778:0, E07000139:7757:67776:0, E09000011:2805:4672:0,
  E07000042:1815:18783:0, S12000050:12345:minutes:0, E07000245:5179:30045:0, E08000007:27096:63796:0,
  W06000004:5819:14999:0 and :1.

## After the fixes of 9 December 2026 (docs/DECISIONS.md, 75)

The 73 votes above (the 37 hidden by `hide-2026-12-08b.sh` and the 36 left hidden) were read again with the fixed
parser, from stored minutes and minutes fetched again here, and checked against the minutes.

- **Read correctly, shown again by `deploy/unhide-2026-12-09.sh` (36):** all 16 Nuneaton votes; Portsmouth
  `4636:19122:0` (now the single-nominee vote on the Licensing Committee's Vice-Chair, 34 for and 6 abstaining, since
  the elections before it are left out), `5327:24099:0` and `:1`, `5848:27074:0`; Fareham's 3; Worcestershire
  `3152:9645:1`; Renfrewshire `4484:14:0`, `5961:11:0`, `5355:13:0`, `4122:6:0` and `6537:7:0`; Manchester's 2; Test
  Valley `2944:5303:0`; Broxtowe `3978:13889:1` and `3954:11234:0`; Causeway Coast and Glens `1-20210504:minutes:0`;
  Stevenage `5741:17628:0`, whose minutes could be fetched this time.
- **Now left out, so they stay hidden and have no page (11):** the elections, Portsmouth `4636:19122:3`, `:5`, `:7`,
  `:9`, `:12`, `:15`, Isle of Wight `1607:6560:0` and `2068:10681:0`, East Sussex `6347:40942:0`; Guildford
  `1264:10456:1` (a member three times on a side of a table); Redbridge `8436:84957:0` (Zammett twice in the garbled
  list).
- **Not checked, so still hidden (26):** Teignbridge `3652:13633:0` (no items fetched for the meeting) and Edinburgh
  `6471:minutes:4`; and the 24 whose minutes couldn't be fetched before and couldn't now (Canterbury 8, East
  Hertfordshire 1, East Lindsey 2, Edinburgh 12, Newark 1; the windows fetched for Mid Devon, Stockport and
  Denbighshire were reset by the sites and not retried).

## The votes gone after the third round, and the fixes of 9 December 2026 (docs/DECISIONS.md, 76)

The server's comparison after the third round (decision 75) gave 62 votes as gone. Each was read again here from
the stored minutes, or from minutes fetched again the way the app fetches them, and its old sides were compared with
the minutes. "Gone" is not always "left out": votes are numbered within their item, so a vote whose item lost an
earlier vote (an election, now left out) comes back under the next number down.

- **Read again after the fixes of 9 December (17), each checked name by name against the minutes:**
  - York `12807:61365:0` (45 for, 1 abstaining) and `12807:61368:0` (43 for, 3 against). Each table lists the Lord
    Mayor twice in the column for, once by name and once with "(Lord Mayor)", under totals that count him once. The
    site showed him twice, 46 and 44 for, and the third round left both votes out.
  - North Hertfordshire `2390:10138:1` (23, 3, 13, as its totals print). "Total For: 39", the end of the vote
    before, was taken for this vote's count.
  - Broxtowe `5333:19274:0` and `820:9946:0` (37 for each, nobody against). Each name's initial is on a line of
    its own in its cell ("D" above "Bagshaw"), and was read as a name. The site showed 53 and 50 for.
  - Guildford `1262:8515:0` (29 for, 9 abstaining), `1441:10445:0` (30, 0, 7), `1465:11683:0` (13, 13, 11) and
    `1264:10456:1` (23, 14, 5). Each agrees with the totals the minutes give in words. Each cell gives "Councillor"
    before every name, with names broken over lines ("Councillor Ramsey" above "Nagaty"). The site showed them
    garbled (30 and 10, 32 and 9, 17, 15 and 16, 24, 18 and 12), with first names and surnames as separate
    entries; no councillor was on a side the minutes don't give them. The same item's other three votes,
    `1264:10456:0` (34, 0, 8), `:2` (40, 0, 2) and `:3` (32, 8, 2), are read for the first time.
  - Stratford-on-Avon `6421:46973:0`, `:3`, `:4`, `:5`, `:7`, `:8`, `:9` and `:10`, read as before the third round:
    10, 26, 1; 10, 26, 1; 13, 23, 1; 13, 23, 1; 3, 26, 1; and 26, 10, 0 three times. "be used instead for: 2.1
    Domestic Abuse Reserve" in the amendment's text was taken for a side's heading. Amendments 2.1, 2.2 and 2.6
    (blocks 1, 2 and 6) were still left out, by an older fault (the text read for one vote overlaps the vote
    before it); they are read since 10 December (below).
- **Still read, under the next number (11):**
  - Milton Keynes `7256:5218:3` is now `:4` (9, 30, 1), and `:8` is now `:9` (25, 30, 0). The old `:5` (9, 28, 1)
    was a wrong reading of amendment F; the new `:6` reads its 45 against, as the minutes print.
  - Hastings `3115:15699:3` is now `:2` (20, 7).
  - Braintree `817:minutes:3` is now `:2` (42, 0, 3; fetched again).
  - Warwick `4088:minutes:2` is now `:0` (43 for).
  - Arun `927:1614:1` is now `:2` (2 abstaining).
  - Worcestershire `2066:6450:1` is now `:0` (37, 13).
  - Portsmouth `4636:19122:2` is now `:0` (34 for, 6 abstaining), as decision 75 says.
  - West Berkshire `7376:83528:2` (24, 10, 4) and Edinburgh `7299:minutes:6` (19, 39) read the same from the
    excerpts the site showed. Their minutes could not be fetched here, so their new numbers are for the server's
    comparison to confirm.
- **Rightly left out (33):**
  - Elections between nominees (23): Stoke-on-Trent `10187:78883:0` and `:1`, `11312:89288:0` and `:1`,
    `11312:89289:0` and `:1` (Lord Mayor and Deputy); Portsmouth `4636:19122:3`, `:5`, `:7`, `:9`, `:12` and `:15`;
    Isle of Wight `1607:6560:0` and `2068:10681:0`; North Kesteven `7410:minutes:0`, `7757:67776:0` and
    `7757:67778:0`; Preston `6807:48457:0`; East Sussex `6347:40942:0`; Warwickshire `4055:13524:0`; North
    Tyneside `1879:13395:0`; West Suffolk `5179:30045:0`; Darlington `2883:13194:0` (chair and vice-chair). The
    Darlington vote was left out without being counted among the votes left out; since 10 December its 14
    elections are counted (below).
  - Words read as names (5): Mid Devon `1813:18106:0` ("Further") and `1815:18783:0` ("Palestine"); Salford
    `2217:minutes:0` ("It": the motion was carried unanimously, and "Against this" begins the next paragraph);
    Warwick `4248:minutes:0` ("This"); North Lanarkshire `12345:minutes:0` ("Coatbridge").
  - Denbighshire `5819:14999:0` and `:1`: the layout with each side after its names and a dash, left out by
    decision 75.
  - Woking `689:8661:0`: the minutes name three against but print "Total against: 2" and "19 votes to 2".
  - Wirral `11447:70830:0`: the minutes list Councillor Cherry Povall both against and abstaining.
  - Redbridge `8436:84957:0`: Zammett twice in a garbled list, as decision 75 says.
- **Not checked (1):** Dorset `234:2449:0`. The site refused the meeting (403), and the site's last reading was
  garbled ("J Andrews: J Andrews").

Eight of the votes read again are hidden from 8 December (York's 2 and Guildford's `8515:0`, `10445:0` and
`10456:0` to `:3`). `deploy/unhide-2026-12-09b.sh` shows them again, once the comparison shows each reads as its
comment there says.

Sites that refused this time: Dorset (403), Edinburgh's and Salford's minutes documents (403, "refused"), and West
Berkshire, Coventry and King's Lynn and West Norfolk, which reset the connection twice.

Expected in the comparison after the fixes of 9 December, from the same reading here of the 74 councils stored on
this machine:
- **New:** the 17 votes above, Guildford's three new ones, and Broxtowe `5333:19253:0` (6 for, 32 against) and
  `:1` (29 for, 9 abstaining), whose tables were left out before.
- **Changed:** about 100 Pembrokeshire votes, where Councillor Steve Alderman is now written "Steve Alderman", not
  "Steve" (the same member, on the same side). No other live vote's sides change: all 10,993 live excerpts were read
  again, and only Pembrokeshire's differ.
- **Votes left out, a few fewer.** Four counted before were not votes ("account for: • The Development Management
  Grant", "Declarations of Interest were received for: Alderman Duddy"), and Stratford's count changes by one.
- **Tables outside the 74 councils** were not read again here, because their minutes are not stored. A council
  whose column tables put an initial on a line of its own may have such votes read whole now, where the site shows
  the initials as separate names. The live table votes with a lone initial are at Brighton and Hove, High Peak,
  Gravesham, Sevenoaks, South Holland, South Kesteven, King's Lynn and West Norfolk, Tamworth, Babergh, Ipswich,
  Malvern Hills and Coventry (54 votes). Check each changed table vote against
  its minutes. Two of them were fetched here (Gravesham `3150:28287:0` and Malvern Hills `2723:22686:0`), and both
  read as before. They are still wrong, from other layouts: an initial at the end of a line in a comma list
  ("J" above "Caller") and an initial after the surname ("Behan" above "B").

## K9's follow-ups, 10 December 2026 (docs/DECISIONS.md, 77)

- **Stratford-on-Avon `6421:46973:1`, `:2` and `:6`** (amendments 2.1, 2.2 and 2.6) are read, each checked name by
  name against the minutes and the counts they print: 2.1 is 10 for, 23 against and 4 abstaining (Bromwich, Hatch,
  Parker and Passingham); 2.2 is 10, 26 and 1 (Bromwich); 2.6 is 10, 23 and 4 (the same four), "The proposal
  therefore fell". Each had been left out because "Abstentions 1 vote (namely, Councillor Bromwich)", or "4 votes",
  closing the amendment before was taken for its own count. The item's other eight votes read as before. Its
  Council Tax resolution (`6421:46976:0`) is still left out: the minutes never close the bracket of the list
  against ("(namely, Councillors Bromwich, ... and Whalley-Hoggins." then "Abstentions"), so no names are read for
  that side.
- **Darlington `2883:13194`**: its 14 elections of chairs and vice chairs ("was duly elected as ...", 14 times in the
  minutes) are counted on the status page among the elections left out.
- **The lists' and document attendance's titles**: the six councillors on Open Council Data's lists whose surname is
  "Alderman" or "Baillie" keep it as their surname. Every name on the lists for 2017 to 2026 was matched to itself
  before and after, and the 8,989 attendance rows stored here (78 councils, Pembrokeshire's "Cynghorydd Sir Steve
  Alderman" among them) match the same members before and after. None of the six councils is read from documents.

Expected in the comparison after the fixes of 9 and 10 December, deployed together:
- **New:** about 25 votes, the 22 above and Stratford-on-Avon's three.
- **Changed:** about 100 Pembrokeshire votes, in how Councillor Steve Alderman is written, and nothing else.
- **Votes left out:** Darlington's 14 elections added to the count, Stratford's three taken off it, and the few
  fewer of 9 December.
