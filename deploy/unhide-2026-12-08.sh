# Show again the hidden named votes of 8 December 2026 that now read correctly (docs/OPERATIONS.md, "After a parser
# fix"; deploy/hide-2026-12-08.sh hid them). The owner runs it once, on the server, from the deploy folder, after the
# fixes are deployed and every council has been read again:
#
#   cd /opt/wherecouncilsstand/deploy && bash unhide-2026-12-08.sh
#
# Of the 185 hidden votes that scripts/compare_votes.py gave as changed, 149 are here. Each was read again from the
# council's own minutes with the current parser on a development machine (fetched at most one request a second, with
# the app's user agent), and its names, sides, printed counts and result were compared with the minutes and with the
# server's new reading (the comparison's lists). The 36 left hidden, and why, are in
# docs/research/unhide-check-2026-12.md. An error on one line (a vote already shown, say) is passed over and the
# script goes on, so it can be run again.
cd "$(dirname "$0")"


# Durham, 73842:0: read again from the minutes; 43 for, 30 against, 1 abstaining, as the minutes print, and no result
# given, since the amendment became the substantive motion (1)
docker compose run --rm -T app councils unhide /votes/E06000047:16670:73842:0 || true

# Dundee (S12000042), "declining to vote": read again from the minutes; every side matches the names and the
# printed counts, and the results ("motion carried", or none) agree with them (10)
docker compose run --rm -T app councils unhide /votes/S12000042:2-20260305:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/S12000042:2-20260305:minutes:1 || true
docker compose run --rm -T app councils unhide /votes/S12000042:2-20260302:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/S12000042:2-20231023:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/S12000042:3-20230626:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/S12000042:3-20230626:minutes:1 || true
docker compose run --rm -T app councils unhide /votes/S12000042:3-20230223:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/S12000042:3-20230223:minutes:1 || true
docker compose run --rm -T app councils unhide /votes/S12000042:3-20230109:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/S12000042:3-20230109:minutes:1 || true

# Portsmouth (E06000044), hidden as partial: read again from the minutes; both sides are now there, and the names
# and counts match the minutes (24/8/2, 28/9/3, 14/26/1, 25/8/8, 26/6/7, 14/21/1). Two names are unmatched: "Mary
# Valley", as the minutes spell Mary Vallely, and "Hannah Brent" in 2022 (6)
docker compose run --rm -T app councils unhide /votes/E06000044:5848:27056:1 || true
docker compose run --rm -T app councils unhide /votes/E06000044:5331:25807:0 || true
docker compose run --rm -T app councils unhide /votes/E06000044:5375:25407:0 || true
docker compose run --rm -T app councils unhide /votes/E06000044:5375:25407:1 || true
docker compose run --rm -T app councils unhide /votes/E06000044:5603:23981:0 || true
docker compose run --rm -T app councils unhide /votes/E06000044:4635:18593:0 || true

# Renfrewshire (S12000038): read again from every Renfrewshire meeting since May 2018; each side is the list the
# minutes give, each count is the printed "N members having voted for ...", and the result is the one the minutes
# declare. Names the council's member list lacks (Adam-McGregor, Dowling, Kennedy before 2022; misspellings such as
# McNaughton) are unmatched, not moved (50)
docker compose run --rm -T app councils unhide /votes/S12000038:6341:15:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5961:17:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5957:15:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5957:13:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5957:11:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5956:11:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5358:19:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5357:24:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5357:24:1 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5357:19:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5357:19:1 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5355:26:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5355:20:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5354:10:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5352:21:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:5219:8:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4901:20:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4901:17:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4901:12:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4899:17:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4899:11:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4484:19:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4484:19:1 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4484:10:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4484:10:1 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4478:21:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4118:43:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4118:38:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:4366:10:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2724:27:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2724:25:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2724:20:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2724:19:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2723:22:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2722:36:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2722:34:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2722:33:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2727:16:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2222:17:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2221:30:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2221:23:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2221:22:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2261:15:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2220:25:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2219:38:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2219:29:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2219:29:1 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2219:28:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2218:44:0 || true
docker compose run --rm -T app councils unhide /votes/S12000038:2218:37:0 || true

# Hidden for the same member twice on one side, where only which member a name is matched to changed (61).
# Each was read again from the minutes: no member is now on a side twice, the counts are those the minutes print
# (or the table's totals), and each new match was checked against the council's member list. Some names are now
# unmatched rather than matched to the wrong person (Nigel Cook, Audrey Nicoll, Eileen Rigby, Nick Horlor, for
# instance); a few are unmatched because the minutes add letters after the name ("MA", "LLB": Barnet)
# Rochford (E07000075), 7
docker compose run --rm -T app councils unhide /votes/E07000075:596:2895:0 || true
docker compose run --rm -T app councils unhide /votes/E07000075:365:1990:0 || true
docker compose run --rm -T app councils unhide /votes/E07000075:265:1216:0 || true
docker compose run --rm -T app councils unhide /votes/E07000075:265:1216:1 || true
docker compose run --rm -T app councils unhide /votes/E07000075:265:1216:2 || true
docker compose run --rm -T app councils unhide /votes/E07000075:265:1216:3 || true
docker compose run --rm -T app councils unhide /votes/E07000075:265:1043:0 || true
# Causeway Coast and Glens (N09000004), 7
docker compose run --rm -T app councils unhide /votes/N09000004:1-20230327:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/N09000004:1-20230220:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/N09000004:1-20230220:minutes:1 || true
docker compose run --rm -T app councils unhide /votes/N09000004:1-20220405:minutes:0 || true
docker compose run --rm -T app councils unhide /votes/N09000004:1-20200512:minutes:1 || true
docker compose run --rm -T app councils unhide /votes/N09000004:1-20200512:minutes:6 || true
docker compose run --rm -T app councils unhide /votes/N09000004:1-20200512:minutes:7 || true
# North Northamptonshire (E06000061), 3
docker compose run --rm -T app councils unhide /votes/E06000061:2380:13615:0 || true
docker compose run --rm -T app councils unhide /votes/E06000061:1960:12389:0 || true
docker compose run --rm -T app councils unhide /votes/E06000061:1960:12389:1 || true
# Tower Hamlets (E09000030), 1
docker compose run --rm -T app councils unhide /votes/E09000030:16386:170309:2 || true
# Central Bedfordshire (E06000056), 4
docker compose run --rm -T app councils unhide /votes/E06000056:5621:46765:0 || true
docker compose run --rm -T app councils unhide /votes/E06000056:5621:46765:1 || true
docker compose run --rm -T app councils unhide /votes/E06000056:5621:46765:2 || true
docker compose run --rm -T app councils unhide /votes/E06000056:5621:46765:3 || true
# Aberdeen (S12000033), 5
docker compose run --rm -T app councils unhide /votes/S12000033:7197:78817:0 || true
docker compose run --rm -T app councils unhide /votes/S12000033:7197:78814:0 || true
docker compose run --rm -T app councils unhide /votes/S12000033:7197:78810:0 || true
docker compose run --rm -T app councils unhide /votes/S12000033:7197:78809:0 || true
docker compose run --rm -T app councils unhide /votes/S12000033:6759:71724:0 || true
# Barnet (E09000003), 16
docker compose run --rm -T app councils unhide /votes/E09000003:10836:34800:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10836:34800:1 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10971:34699:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10971:34699:1 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10237:33699:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10237:33699:1 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10236:33364:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10235:31820:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:10235:31820:1 || true
docker compose run --rm -T app councils unhide /votes/E09000003:9955:30301:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:9955:30300:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:9955:30300:1 || true
docker compose run --rm -T app councils unhide /votes/E09000003:9955:30300:2 || true
docker compose run --rm -T app councils unhide /votes/E09000003:9953:29598:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:9456:27720:0 || true
docker compose run --rm -T app councils unhide /votes/E09000003:9456:27720:1 || true
# Torfaen (W06000020), 5
docker compose run --rm -T app councils unhide /votes/W06000020:7390:25354:0 || true
docker compose run --rm -T app councils unhide /votes/W06000020:7390:25354:1 || true
docker compose run --rm -T app councils unhide /votes/W06000020:7172:24427:0 || true
docker compose run --rm -T app councils unhide /votes/W06000020:7172:24427:1 || true
docker compose run --rm -T app councils unhide /votes/W06000020:5485:14774:0 || true
# Stockton-on-Tees (E06000004), 6
docker compose run --rm -T app councils unhide /votes/E06000004:4236:4363:0 || true
docker compose run --rm -T app councils unhide /votes/E06000004:4236:4363:1 || true
docker compose run --rm -T app councils unhide /votes/E06000004:4236:4363:2 || true
docker compose run --rm -T app councils unhide /votes/E06000004:4236:4363:3 || true
docker compose run --rm -T app councils unhide /votes/E06000004:4236:4363:4 || true
docker compose run --rm -T app councils unhide /votes/E06000004:4236:4363:5 || true
# Test Valley (E07000093), 1
docker compose run --rm -T app councils unhide /votes/E07000093:3226:6561:0 || true
# Thanet (E07000114), 1
docker compose run --rm -T app councils unhide /votes/E07000114:6087:39096:0 || true
# Oldham (E08000004), 4
docker compose run --rm -T app councils unhide /votes/E08000004:8538:43438:0 || true
docker compose run --rm -T app councils unhide /votes/E08000004:8538:43438:1 || true
docker compose run --rm -T app councils unhide /votes/E08000004:8538:43438:2 || true
docker compose run --rm -T app councils unhide /votes/E08000004:8256:41628:0 || true
# Wigan (E08000010), 1
docker compose run --rm -T app councils unhide /votes/E08000010:6051:45456:0 || true

# Hidden for the same member twice on one side, where only which member a name is matched to changed, and whose
# minutes could not be read again here (21): the site refused or reset the connection, or no longer gives the
# minutes through its web service. They are shown again on the parser's rule: a vote read from the text of the
# minutes (these councils give named votes as text, as another of each council's votes shows) is left out whenever
# one member would be on a side twice (votes.refusal), so the duplicate cannot come back. In each, the name that
# moved now goes to the member who has that name elsewhere in the comparison (Knowsley: J Morgan and G J Morgan,
# A Harvey and Mrs M Harvey; Plymouth: Mike and Sam Leaves; Bury: Sarah Southworth; Flintshire: Christine Jones,
# Jean Davies), or is unmatched (Hounslow: Junue Mir; Cheshire West: Christine Walker). Leave this group out to
# show only votes checked against their minutes
# Cheshire West and Chester (E06000050), 1
docker compose run --rm -T app councils unhide /votes/E06000050:7264:63773:0 || true
# Flintshire (W06000005), 1
docker compose run --rm -T app councils unhide /votes/W06000005:4371:18309:1 || true
# Plymouth (E06000026), 3
docker compose run --rm -T app councils unhide /votes/E06000026:9346:94071:0 || true
docker compose run --rm -T app councils unhide /votes/E06000026:9346:94068:0 || true
docker compose run --rm -T app councils unhide /votes/E06000026:9346:94067:0 || true
# Hounslow (E09000018), 2
docker compose run --rm -T app councils unhide /votes/E09000018:12574:126849:0 || true
docker compose run --rm -T app councils unhide /votes/E09000018:12574:126849:1 || true
# Knowsley (E08000011), 11
docker compose run --rm -T app councils unhide /votes/E08000011:9306:39246:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:9306:39245:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:9051:37607:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:9051:37606:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:7903:34942:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:7903:34941:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:7676:33153:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:7676:33152:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:7454:31671:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:7454:31670:0 || true
docker compose run --rm -T app councils unhide /votes/E08000011:7501:30944:0 || true
# Bury (E08000002), 3
docker compose run --rm -T app councils unhide /votes/E08000002:2381:9276:0 || true
docker compose run --rm -T app councils unhide /votes/E08000002:2381:9276:1 || true
docker compose run --rm -T app councils unhide /votes/E08000002:2381:9276:2 || true
