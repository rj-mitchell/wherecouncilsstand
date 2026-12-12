# Show again the hidden named votes that the parser fixes of the fifth set (docs/DECISIONS.md, 79) read correctly.
# The owner runs it once, on the server, from the deploy folder, after the fixes are deployed, every council has been
# read again and the comparison checked (docs/OPERATIONS.md, "After a parser fix"):
#
#   cd /opt/wherecouncilsstand/deploy && bash unhide-2026-12-12.sh
#
# 38 of the 67 votes hidden on 11 December (hide-2026-12-11.sh and hide-2026-12-11b.sh). Each was read again on a
# development machine with the fixed parser, from the council's minutes, and its names and sides were checked against
# the minutes and the totals they print. Each comment gives what the vote should now show: before running the script,
# check in the comparison's list of hidden votes that each reads so. Not here: the 7 the fixes now leave out (their
# tables disagree with their own totals), and the 21 of Coventry and 1 of Ipswich, whose sites refuse the development
# machine, so they could not be checked against the minutes. An error on one line (a vote already shown, say) is
# passed over and the script goes on, so it can be run again.
cd "$(dirname "$0")"

# Broxtowe (E07000172): initials on a line of their own above the surname ("B C" above "Carr", "D D" above "Pringle")
# and "T Roberts-" above "Thomson" are one name each. 446:4931:0 and 298:3084:0 print no totals: checked against the
# names in the minutes (8)
docker compose run --rm -T app councils unhide /votes/E07000172:206:225:0 || true      # 29, 5, 4; no result
docker compose run --rm -T app councils unhide /votes/E07000172:3975:12477:0 || true   # 32, 3, 6; no result
docker compose run --rm -T app councils unhide /votes/E07000172:446:4678:0 || true     # 37, 1, 1; no result
docker compose run --rm -T app councils unhide /votes/E07000172:808:6975:0 || true     # 10, 0, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000172:821:9932:0 || true     # 16, 18, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000172:821:9932:1 || true     # 18, 16, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000172:446:4931:0 || true     # 38, 0, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000172:298:3084:0 || true     # 17, 22, 1; no result

# King's Lynn and West Norfolk (E07000146): "M de" above "Whalley" is one name, and a member's vote written as a word
# under its side's heading is read on that side, the heading row no member. Every count agrees with the table's
# totals row (9)
docker compose run --rm -T app councils unhide /votes/E07000146:3854:22782:0 || true   # 9, 37, 5; no result
docker compose run --rm -T app councils unhide /votes/E07000146:4435:25935:0 || true   # 49, 0, 1; no result
docker compose run --rm -T app councils unhide /votes/E07000146:4435:25937:2 || true   # 34, 17, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000146:4868:30731:0 || true   # 17, 28, 2; no result
docker compose run --rm -T app councils unhide /votes/E07000146:4868:30731:1 || true   # 19, 26, 2; no result
docker compose run --rm -T app councils unhide /votes/E07000146:4868:30731:4 || true   # 29, 10, 5; no result
docker compose run --rm -T app councils unhide /votes/E07000146:5384:35225:0 || true   # 18, 24, 2; no result
docker compose run --rm -T app councils unhide /votes/E07000146:6725:44407:0 || true   # 35, 12, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000146:6841:44819:0 || true   # 36, 0, 0; no result

# York (E06000014): "Cllr D" above "Taylor", "Kallum" above "Taylor", "Lord" above "Mayor (Cllr Orrell)" and the like
# are one name each. Every count agrees with the table's totals row (20)
docker compose run --rm -T app councils unhide /votes/E06000014:10453:49696:0 || true   # 21, 0, 23; no result
docker compose run --rm -T app councils unhide /votes/E06000014:15004:69550:0 || true   # 42, 0, 4; no result
docker compose run --rm -T app councils unhide /votes/E06000014:15004:69549:0 || true   # 24, 21, 1; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13928:67009:0 || true   # 43, 0, 4; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13928:67008:0 || true   # 19, 24, 4; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13928:67008:1 || true   # 22, 24, 1; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13928:67008:2 || true   # 3, 24, 20; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13928:67008:3 || true   # 24, 22, 1; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13928:67007:0 || true   # 43, 0, 4; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13925:65449:0 || true   # 13, 25, 3; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13925:65449:1 || true   # 25, 13, 3; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13284:64516:0 || true   # 17, 24, 3; no result
docker compose run --rm -T app councils unhide /votes/E06000014:12807:61366:2 || true   # 26, 19, 1; no result
docker compose run --rm -T app councils unhide /votes/E06000014:13092:58940:1 || true   # 21, 25, 1; no result
docker compose run --rm -T app councils unhide /votes/E06000014:12406:56774:0 || true   # 22, 20, 3; no result
docker compose run --rm -T app councils unhide /votes/E06000014:10456:51773:0 || true   # 13, 27, 4; no result
docker compose run --rm -T app councils unhide /votes/E06000014:10456:51773:1 || true   # 4, 40, 0; no result
docker compose run --rm -T app councils unhide /votes/E06000014:10456:51773:2 || true   # 27, 17, 0; no result
docker compose run --rm -T app councils unhide /votes/E06000014:10456:51771:0 || true   # 27, 17, 0; no result
docker compose run --rm -T app councils unhide /votes/E06000014:11001:49082:0 || true   # 23, 15, 6; no result

# Pembrokeshire (W06000009): the note in square brackets after the list no longer takes Councillor Michael Williams
# with it; the minutes print 30 and 22 (1)
docker compose run --rm -T app councils unhide /votes/W06000009:4789:38863:0 || true   # 30, 22, 0; carried
