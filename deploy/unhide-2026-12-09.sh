# Show again the hidden named votes that the parser fixes of 9 December 2026 (docs/DECISIONS.md, 75) read correctly.
# The owner runs it once, on the server, from the deploy folder, after the fixes are deployed, every council has been
# read again and the comparison checked (docs/OPERATIONS.md, "After a parser fix"):
#
#   cd /opt/wherecouncilsstand/deploy && bash unhide-2026-12-09.sh
#
# 36 votes. Each was read again on a development machine with the fixed parser, from the council's minutes (stored,
# or fetched at most one request a second with the app's user agent), and its names, sides, printed counts and result
# were checked against the minutes. Each comment gives what the vote should now show: before running the script,
# check in the comparison's list of hidden votes that each reads so. The rest stay hidden (elections, now left out;
# Guildford and Redbridge, left out; votes whose minutes couldn't be fetched to check). An error on one line (a vote
# already shown, say) is passed over and the script goes on, so it can be run again.
cd "$(dirname "$0")"

# Nuneaton and Bedworth (E07000219): the names beside the page numbers and the two names with no comma are read; each
# side now has every name the minutes give, and the abstainers of 1-20230913 are no longer shown against (16)
docker compose run --rm -T app councils unhide /votes/E07000219:1-20200715:minutes:0 || true   # 16, 17; lost
docker compose run --rm -T app councils unhide /votes/E07000219:1-20210421:minutes:1 || true   # 19, 14; carried
docker compose run --rm -T app councils unhide /votes/E07000219:1-20210421:minutes:3 || true   # 18, 15; carried
docker compose run --rm -T app councils unhide /votes/E07000219:1-20210421:minutes:5 || true   # 30, 3; carried
docker compose run --rm -T app councils unhide /votes/E07000219:1-20211201:minutes:0 || true   # 30, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000219:1-20221214:minutes:0 || true   # 2, 24, 2; lost
docker compose run --rm -T app councils unhide /votes/E07000219:1-20230913:minutes:0 || true   # 2, 25, 4; lost
docker compose run --rm -T app councils unhide /votes/E07000219:1-20240221:minutes:0 || true   # 6, 22; no result
docker compose run --rm -T app councils unhide /votes/E07000219:1-20241004:minutes:3 || true   # 34, 0; carried
docker compose run --rm -T app councils unhide /votes/E07000219:1-20241211:minutes:0 || true   # 20, 14; carried
docker compose run --rm -T app councils unhide /votes/E07000219:1-20250219:minutes:3 || true   # 14, 20; lost
docker compose run --rm -T app councils unhide /votes/E07000219:1-20250219:minutes:5 || true   # 34, 0; no result
docker compose run --rm -T app councils unhide /votes/E07000219:1-20250219:minutes:6 || true   # 32, 2; carried
docker compose run --rm -T app councils unhide /votes/E07000219:1-20260225:minutes:1 || true   # 17, 21; lost
docker compose run --rm -T app councils unhide /votes/E07000219:1-20260225:minutes:2 || true   # 20, 18; carried
docker compose run --rm -T app councils unhide /votes/E07000219:1-20260701:minutes:0 || true   # 23, 8, 2; carried

# Portsmouth (E06000044): 19122:0 is now, after the elections before it are left out, the vote on the Vice-Chair of
# the Licensing Committee, with one nominee; the Lord Mayor is one abstainer; Swann is read (4)
docker compose run --rm -T app councils unhide /votes/E06000044:4636:19122:0 || true   # 34, 0, 6; carried
docker compose run --rm -T app councils unhide /votes/E06000044:5327:24099:0 || true   # 9, 31, 1; lost
docker compose run --rm -T app councils unhide /votes/E06000044:5327:24099:1 || true   # 40, 0, 1; carried
docker compose run --rm -T app councils unhide /votes/E06000044:5848:27074:0 || true   # 25, 0, 8; carried

# Fareham (E07000087): the budget vote's bracketed list is read name by name (3)
docker compose run --rm -T app councils unhide /votes/E07000087:3950:20059:0 || true   # 26, 1; carried
docker compose run --rm -T app councils unhide /votes/E07000087:3847:17914:0 || true   # 26, 2, 1; carried
docker compose run --rm -T app councils unhide /votes/E07000087:3569:14515:0 || true   # 27, 2; carried

# Worcestershire (E10000034): "Those abstaining were Prof J W Raine (1)" is read (1)
docker compose run --rm -T app councils unhide /votes/E10000034:3152:9645:1 || true   # 14, 36, 1; lost

# Renfrewshire (S12000038): the motion's text is no longer read as names, McCartin is read, and "both fell" gives no
# result; each equals the minutes' "N members having voted for ..." (5)
docker compose run --rm -T app councils unhide /votes/S12000038:4484:14:0 || true   # 23 motion, 20 amendment; motion carried
docker compose run --rm -T app councils unhide /votes/S12000038:5961:11:0 || true   # 23 motion, 11 amendment, 7; motion carried
docker compose run --rm -T app councils unhide /votes/S12000038:5355:13:0 || true   # 25 motion, 5 amendment, 13; motion carried
docker compose run --rm -T app councils unhide /votes/S12000038:4122:6:0 || true    # 21 motion, 19 amendment, 1; motion carried
docker compose run --rm -T app councils unhide /votes/S12000038:6537:7:0 || true    # 24 motion, 16 amendment; no result

# Manchester (E08000003): the abstainers' list ends at the bracket of prose and at "Interests were declared" (2)
docker compose run --rm -T app councils unhide /votes/E08000003:5335:19919:0 || true   # 88, 0, 6 (with Power); no result
docker compose run --rm -T app councils unhide /votes/E08000003:5335:19920:0 || true   # 65, 0, 3 (with Steven); no result

# Tables: Test Valley's repeated heading is not a name; Broxtowe's "A W G A Stockwell" is one member (3)
docker compose run --rm -T app councils unhide /votes/E07000093:2944:5303:0 || true    # 22, 13, 1; no result
docker compose run --rm -T app councils unhide /votes/E07000172:3978:13889:1 || true   # 27, 0, 11; no result
docker compose run --rm -T app councils unhide /votes/E07000172:3954:11234:0 || true   # 41, 0, 0; no result

# Causeway Coast and Glens (N09000004): "As Chair of ..." is no abstainer, and Peacock is read (1)
docker compose run --rm -T app councils unhide /votes/N09000004:1-20210504:minutes:0 || true   # 26, 0, 9; carried

# Stevenage (E07000243): its minutes could be fetched this time; sides as the minutes give them, with no member
# twice (1)
docker compose run --rm -T app councils unhide /votes/E07000243:5741:17628:0 || true   # 27, 6; no result
