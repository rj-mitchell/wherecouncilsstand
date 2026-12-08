# Hide the named votes on the live site found wrong while checking the votes shown again by unhide-2026-12-08.sh
# (docs/research/unhide-check-2026-12.md gives the evidence for each). The owner runs it once, on the server, from the
# deploy folder:
#
#   cd /opt/wherecouncilsstand/deploy && bash hide-2026-12-08b.sh
#
# 37 votes. Each was read from the council's minutes on a development machine with the current parser, or from the
# minutes quoted on the vote's own page, and each disagrees with the minutes in the way its group says. Each note is
# what a reader sees in the vote's place. A vote is shown again only once a parser fix reads it correctly and it has
# been checked against the minutes. An error on one line (a vote already hidden, say) is passed over and the script
# goes on, so it can be run again.
cd "$(dirname "$0")"


# Nuneaton and Bedworth (E07000219): a name next to the page number printed in the minutes ("J. - 73 - Jackson",
# "K. Wilson - 58 - AGAINST") is left out, and two names with no comma between them ("T. Venson C. Watkins") are
# read as one. Each of these has one name, or two, fewer than the minutes give (16)
docker compose run --rm -T app councils hide /votes/E07000219:1-20200715:minutes:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20210421:minutes:1 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20210421:minutes:3 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20210421:minutes:5 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20211201:minutes:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20221214:minutes:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20230913:minutes:0 --note "We are checking this vote: two councillors named in the minutes are missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20240221:minutes:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20241004:minutes:3 --note "We are checking this vote: two councillors' names were read as one, so one is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20241211:minutes:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20250219:minutes:3 --note "We are checking this vote: two councillors' names were read as one, so one is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20250219:minutes:5 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20250219:minutes:6 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20260225:minutes:1 --note "We are checking this vote: two councillors' names were read as one, so one is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20260225:minutes:2 --note "We are checking this vote: two councillors named in the minutes are missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000219:1-20260701:minutes:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true

# Portsmouth (E06000044), 17 May 2022: votes between two nominees for a chair, where only the nominee's name is read
# as voting and the roll call (about 20 names for each) is lost (7)
docker compose run --rm -T app councils hide /votes/E06000044:4636:19122:0 --note "We are checking this vote: it was a vote between two nominees, and only one name was read." || true
docker compose run --rm -T app councils hide /votes/E06000044:4636:19122:3 --note "We are checking this vote: it was a vote between two nominees, and only one name was read." || true
docker compose run --rm -T app councils hide /votes/E06000044:4636:19122:5 --note "We are checking this vote: it was a vote between two nominees, and only one name was read." || true
docker compose run --rm -T app councils hide /votes/E06000044:4636:19122:7 --note "We are checking this vote: it was a vote between two nominees, and only one name was read." || true
docker compose run --rm -T app councils hide /votes/E06000044:4636:19122:9 --note "We are checking this vote: it was a vote between two nominees, and only one name was read." || true
docker compose run --rm -T app councils hide /votes/E06000044:4636:19122:12 --note "We are checking this vote: it was a vote between two nominees, and only one name was read." || true
docker compose run --rm -T app councils hide /votes/E06000044:4636:19122:15 --note "We are checking this vote: it was a vote between two nominees, and only one name was read." || true

# Elections between two nominees decided on the casting vote: only the chair's casting vote is read as the "for"
# side, and the roll call is lost (3)
docker compose run --rm -T app councils hide /votes/E06000046:1607:6560:0 --note "We are checking this vote: it was a vote between two nominees decided on the chair's casting vote, and only that casting vote was read." || true
docker compose run --rm -T app councils hide /votes/E06000046:2068:10681:0 --note "We are checking this vote: it was a vote between two nominees decided on the chair's casting vote, and only that casting vote was read." || true
docker compose run --rm -T app councils hide /votes/E10000011:6347:40942:0 --note "We are checking this vote: it was a vote between two nominees decided on the chair's casting vote, and only that casting vote was read." || true

# Fareham (E07000087): the budget vote's list of names, in brackets, is read as one name and matched to one
# councillor (3)
docker compose run --rm -T app councils hide /votes/E07000087:3950:20059:0 --note "We are checking this vote: the list of councillors voting for was read as a single name." || true
docker compose run --rm -T app councils hide /votes/E07000087:3847:17914:0 --note "We are checking this vote: the list of councillors voting for was read as a single name." || true
docker compose run --rm -T app councils hide /votes/E07000087:3569:14515:0 --note "We are checking this vote: the list of councillors voting for was read as a single name." || true

# Portsmouth (E06000044): "Councillor Jason Fazackarley, Lord Mayor" read as two abstainers (2, where the minutes
# give 1); and a last name before "No members voted against" left out (24 for, where the minutes give 25) (3)
docker compose run --rm -T app councils hide /votes/E06000044:5327:24099:0 --note "We are checking this vote: the Lord Mayor was counted twice among those abstaining." || true
docker compose run --rm -T app councils hide /votes/E06000044:5327:24099:1 --note "We are checking this vote: the Lord Mayor was counted twice among those abstaining." || true
docker compose run --rm -T app councils hide /votes/E06000044:5848:27074:0 --note "We are checking this vote: one councillor named in the minutes is missing from it." || true

# An abstention the minutes give is left out (3)
docker compose run --rm -T app councils hide /votes/E10000034:3152:9645:1 --note "We are checking this vote: a councillor who abstained, according to the minutes, is missing from it." || true
docker compose run --rm -T app councils hide /votes/E07000045:3652:13633:0 --note "We are checking this vote: a councillor who abstained, according to the minutes, is missing from it." || true
docker compose run --rm -T app councils hide /votes/S12000036:6471:minutes:4 --note "We are checking this vote: a councillor who abstained, according to the minutes, is missing from it." || true

# Renfrewshire (S12000038): words from the minutes read as names, and a result the minutes do not give (2)
docker compose run --rm -T app councils hide /votes/S12000038:4484:14:0 --note "We are checking this vote: words from the minutes were read as councillors' names, and the councillors who voted for the motion are missing." || true
docker compose run --rm -T app councils hide /votes/S12000038:6537:7:0 --note "We are checking this vote: it shows the motion as carried, but the minutes say neither the motion nor the amendment had the two-thirds majority needed, and both fell." || true
