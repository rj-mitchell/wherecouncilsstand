# Run on 11 December 2026 on the server as one-liners, not from this file: kept as the record of what was hidden.
# Hide the named votes on the live site that the fourth set of parser fixes (docs/DECISIONS.md, 76 and 77) changed or
# added, and that disagree with the council's minutes. Found by checking every vote the server's comparison of
# 11 December 2026 gave as changed or new (Pembrokeshire's 289 changed votes were checked before and are right). The
# owner runs it once, on the server, from the deploy folder:
#
#   cd /opt/wherecouncilsstand/deploy && bash hide-2026-12-11.sh
#
# 33 votes. Each was read against the council's minutes (fetched on a development machine), or, where the council's
# site refused the development machine (Coventry, Ipswich), against what the vote's own page shows, in the way its
# group says. Each note is what a reader sees in the vote's place. A vote is shown again only once a parser fix reads
# it correctly and it has been checked against the minutes. An error on one line (a vote already hidden, say) is
# passed over and the script goes on, so it can be run again.
cd "$(dirname "$0")"


# Broxtowe (E07000172): a cell that gives two or more initials on a line of their own above the surname ("B C" above
# "Carr", "S A" above "Bagshaw") is read as two names, the initials one and the surname another; the fix of
# 9 December joins only a single initial. The minutes give 29, 5, 4; 32, 3, 6; 37, 1, 1; and 10, 0, 0. The site
# shows 31, 9, 7; 44, 4, 9; 56, 1, 1; and 15, 0, 0 (4)
docker compose run --rm -T app councils hide /votes/E07000172:206:225:0 --note "We are checking this vote: councillors’ initials were read as names of their own, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000172:3975:12477:0 --note "We are checking this vote: councillors’ initials were read as names of their own, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000172:446:4678:0 --note "We are checking this vote: councillors’ initials were read as names of their own, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000172:808:6975:0 --note "We are checking this vote: councillors’ initials were read as names of their own, so it shows more votes than the minutes give." || true

# King's Lynn and West Norfolk (E07000146): "M de" above "Whalley" (and "De" above "Whalley") in a cell is read as
# two names, so each of these shows one vote more on Councillor de Whalley's side than the totals row the minutes
# print (9, 37, 5 shown as 9, 37, 6; 34, 17, 0 as 33, 18, 0 with E Nockolds listed twice in the minutes; 49, 0, 1 as
# 50, 0, 1; 34, 17, 0 as 34, 18, 0; 17, 28, 2 as 18, 28, 2; 19, 26, 2 as 20, 26, 2; 29, 10, 5 as 29, 10, 6; 18, 24,
# 2 as 19, 24, 2). Every other name is on the side the minutes give (8)
docker compose run --rm -T app councils hide /votes/E07000146:3854:22782:0 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000146:3854:22782:1 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000146:4435:25935:0 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000146:4435:25937:2 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000146:4868:30731:0 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000146:4868:30731:1 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000146:4868:30731:4 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000146:5384:35225:0 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true

# York (E06000014), 19 July 2018: "Lord" above "Mayor (Cllr Orrell)" is read as two names ("Lord" and the Lord
# Mayor), 24 abstaining where the table's totals give 23 (1)
docker compose run --rm -T app councils hide /votes/E06000014:10453:49696:0 --note "We are checking this vote: the Lord Mayor was read as two people, so it shows one vote more than the minutes give." || true

# Pembrokeshire (W06000009), 16 July 2020: "... Jacob Williams and Michael Williams [22] [Councillors Di Clements and
# Sam Kurtz were not present ...]": the bracketed note after the list loses the last name, so Councillor Michael
# Williams is missing from those against (21 shown, 22 printed) (1)
docker compose run --rm -T app councils hide /votes/W06000009:4789:38863:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true

# Ipswich (E07000202), 27 February 2019: the word "Total" from the table is read as a councillor voting for (31 for
# shown, "Total" among them). Ipswich's site refuses the development machine, so this is from the vote's own page (1)
docker compose run --rm -T app councils hide /votes/E07000202:2035:13287:0 --note "We are checking this vote: a word in the table was read as a councillor’s name, so it shows one vote more than the minutes give." || true

# Coventry (E08000026): Coventry's site refuses the development machine, so these are from the votes' own pages.
# (a) "AS" above "Khan" and "Lord" above "Mayor" are read as two names each ("AS" and "Khan", "Lord" and "Mayor",
# none of them matched), one or two votes more than were cast (3)
docker compose run --rm -T app councils hide /votes/E08000026:12235:32708:0 --note "We are checking this vote: two councillors’ names were each read as two, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E08000026:12237:33127:2 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E08000026:13082:40650:0 --note "We are checking this vote: one councillor’s name was read as two, and many councillors are missing from it." || true
# (b) One side's list runs on into a second column with no heading ("For |  | Against | Abstain", "For | Against |  |
# Abstain", or "... | Abstain |  |  "), which is not read: that side stops part of the way through the alphabet
# (Akhtar to Lancaster, Abbott to Mutton, Agboola to Jobbar; or every Labour councillor but the six after Singh),
# while the other side runs from A to W, and the 2023 budget and council tax votes show 30 of the council's 54
# members (13 + 17) (14)
docker compose run --rm -T app councils hide /votes/E08000026:11759:27894:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:11937:30690:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12237:33127:1 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12520:34365:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12520:34403:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12524:35516:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12524:35517:2 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12834:38155:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12834:38156:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12834:38156:1 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:13077:39143:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:13077:39143:1 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:13082:40650:1 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:13534:46064:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
# (c) 21 May 2026: the same layout with a heading cell over two columns ("For" over both columns of names): the
# second column of those for (Lepoidevin to Tucker, the Lord Mayor among them) is shown as voting against, and the
# Reform UK councillors, who voted against in the same meeting's other vote, as abstaining (1)
docker compose run --rm -T app councils hide /votes/E08000026:13534:46061:0 --note "We are checking this vote: the table in the minutes was read a column out, so councillors may be shown on the wrong side." || true
