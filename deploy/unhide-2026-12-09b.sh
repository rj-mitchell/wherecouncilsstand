# Show again the hidden named votes that the parser fixes of the fourth set (docs/DECISIONS.md, 76) read correctly.
# The owner runs it once, on the server, from the deploy folder, after the fixes are deployed, every council has been
# read again and the comparison checked (docs/OPERATIONS.md, "After a parser fix"):
#
#   cd /opt/wherecouncilsstand/deploy && bash unhide-2026-12-09b.sh
#
# 8 votes, hidden on 8 December for one councillor read twice on the same side. Each was read again on a development
# machine with the fixed parser, from the council's stored minutes, and its names and sides were checked against the
# tables in the minutes and the totals they print. Each comment gives what the vote should now show: before running
# the script, check in the comparison's list of hidden votes that each reads so. An error on one line (a vote already
# shown, say) is passed over and the script goes on, so it can be run again.
cd "$(dirname "$0")"

# York (E06000014): the Lord Mayor, listed by name and again with his title, is counted once, as the table's totals
# count him (2)
docker compose run --rm -T app councils unhide /votes/E06000014:12807:61365:0 || true   # 45, 0, 1; no result
docker compose run --rm -T app councils unhide /votes/E06000014:12807:61368:0 || true   # 43, 3, 0; no result

# Guildford (E07000209): names broken over two lines of a cell are one name each, and every count agrees with the
# totals the minutes give in words (6)
docker compose run --rm -T app councils unhide /votes/E07000209:1262:8515:0 || true    # 29, 0, 9; no result
docker compose run --rm -T app councils unhide /votes/E07000209:1441:10445:0 || true   # 30, 0, 7; no result
docker compose run --rm -T app councils unhide /votes/E07000209:1264:10456:0 || true   # 34, 0, 8; no result
docker compose run --rm -T app councils unhide /votes/E07000209:1264:10456:1 || true   # 23, 14, 5; no result
docker compose run --rm -T app councils unhide /votes/E07000209:1264:10456:2 || true   # 40, 0, 2; no result
docker compose run --rm -T app councils unhide /votes/E07000209:1264:10456:3 || true   # 32, 8, 2; no result
