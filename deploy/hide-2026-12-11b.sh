# Run on 11 December 2026 on the server as one-liners, not from this file: kept as the record of what was hidden.
# Hide named votes on the live site found wrong while checking the comparison of 11 December 2026, but outside it:
# they read the same before and after the fourth set of parser fixes, so the comparison did not list them. The owner
# runs it once, on the server, from the deploy folder, after hide-2026-12-11.sh:
#
#   cd /opt/wherecouncilsstand/deploy && bash hide-2026-12-11b.sh
#
# 34 votes. Each group says how it was found: read against the council's minutes on a development machine, or from
# fragments of names on the vote's own page that are no councillor's (an initial alone, "Lord" alone) beside the rest
# of the same name. Each note is what a reader sees in the vote's place. An error on one line is passed over and the
# script goes on, so it can be run again.
cd "$(dirname "$0")"


# York (E06000014): a name broken over two lines of a cell is read as two names: "Cllr D" above "Taylor", "Cllr K"
# above "Taylor", "Cllr B" above "Burton" and "Cllr J" above "Burton" (read as "B", "J" and one "Burton"), "Kallum" and
# "Taylor" (read apart), "Cllr K" above "Myers", and "Lord" above "Mayor (Cllr Cullwick)" or "(Lord" above "Mayor)". The fix
# of 9 December joins only an initial alone on its line, not "Cllr D". Each shows one vote or more beyond the table's
# totals; checked against the minutes for 13928:67008 (19, 24, 4 shown as 20, 25, 4; 22, 24, 1 as 23, 25, 1; 3, 24,
# 20 as 3, 25, 20; 24, 22, 1 as 25, 24, 1) and 13284:64516:0 (17, 24, 3 shown as 17, 25, 3), and from the unmatched
# fragments on each vote's own page for the rest (25)
docker compose run --rm -T app councils hide /votes/E06000014:15004:69550:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:15004:69549:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13928:67009:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13928:67008:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13928:67008:1 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13928:67008:2 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13928:67008:3 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13928:67007:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13925:65449:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13925:65449:1 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13284:64516:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:12808:62018:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:12808:62018:1 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:12808:62018:2 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:12808:62018:3 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:12807:61366:2 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:13092:58940:1 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:12628:58216:2 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:12406:56774:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:11122:54701:3 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:10456:51773:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:10456:51773:1 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:10456:51773:2 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:10456:51771:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E06000014:11001:49082:0 --note "We are checking this vote: names broken over two lines were read as two names each, so it shows more votes than the minutes give." || true

# Broxtowe (E07000172): "D D" above "Pringle" read as two names (821:9932, checked: 16 for and 18 against shown as 17
# and 18, and the reverse), "T Roberts-" above "Thomson" read as two (446:4931:0, checked: 38 for shown as 39), and
# "D D" alone on 298:3084:0's page (4)
docker compose run --rm -T app councils hide /votes/E07000172:821:9932:0 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000172:821:9932:1 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000172:446:4931:0 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true
docker compose run --rm -T app councils hide /votes/E07000172:298:3084:0 --note "We are checking this vote: one councillor’s name was read as two, so it shows one vote more than the minutes give." || true

# King's Lynn and West Norfolk (E07000146), checked against the minutes: a table with a member's vote written as a
# word in a column of its own side ("Name | For | Against | Abstain", "Coates |  | Against |"). Its heading row is read
# as a member ("Name" voting for, "For" voting against, and "Councillor" as a name with nothing left of it), and the
# names of those against are lost: 35 for and 12 against in the minutes, 36 and 1 on the site; 36 for in the
# minutes, 37 on the site (2)
docker compose run --rm -T app councils hide /votes/E07000146:6725:44407:0 --note "We are checking this vote: the councillors who voted against are missing from it, and words from the table were read as names." || true
docker compose run --rm -T app councils hide /votes/E07000146:6841:44819:0 --note "We are checking this vote: a heading in the table was read as a councillor, so it shows one vote more than the minutes give." || true

# Coventry (E08000026), from the votes' own pages (Coventry's site refuses the development machine): the same layout
# as hide-2026-12-11.sh's group (b), a side's names running on into a column with no heading, not read. 22 for at
# the council tax meeting of 20 February 2024; 14 and 17 at the budget meeting of 22 February 2022 (3)
docker compose run --rm -T app councils hide /votes/E08000026:13082:40649:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12524:35517:0 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
docker compose run --rm -T app councils hide /votes/E08000026:12524:35517:1 --note "We are checking this vote: the minutes list one side’s councillors in more than one column and only one was read, so councillors are missing from it." || true
