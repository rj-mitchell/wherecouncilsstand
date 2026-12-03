# Letters to councils

Requests for permission to read councils' meetings sites where the site refuses or doesn't answer the server
(docs/DECISIONS.md, 2: such sites are asked for permission). `scripts/outreach.py` writes them from the
registry and the addresses each council publishes (`needs_asking`); they are kept here as the record of who was
asked, and when. Since decision 21 (6 November 2026) robots.txt isn't treated as a barrier, so councils whose
robots.txt forbids crawling are read and are not written to. Hull's letter asks about its site not answering the
server, and replaces its earlier letter about robots.txt.

Each batch is a folder named for the month it was written in:

- `2026-11/`: councils whose meetings sites refuse the server or don't answer it (written again on 3 December
  2026, with the addresses checked against the councils' own pages).
- `2026-12/`: the six councils whose minutes documents are refused although their Modern.gov web service answers
  (`DOCUMENTS` in the script), the four whose own websites refuse the server (`WEBSITES`), and two letters written by
  hand, which the script leaves alone: to the supplier of Public Minutes, and to Glasgow City Council about named
  votes. [`2026-12/SENDING.md`](2026-12/SENDING.md) is the order to send every unsent letter in, Surrey's first, with
  a column for the date sent and the reply.

Each starts with its To: (and Cc:, where a council's officer is copied in) and Subject: lines, and is sent by the
owner, by hand, from the charity's email account, not from the server, one at a time: the lines go into the
email's own fields and the text below them into its body (`family/LETTERS.md` in the charity's repository, "The
rule"). Letters give the charity's address, admin@wheretheystand.uk, which reaches the same inbox, never the
operations account's (`family/GLOSSARY.md`, "Contacts"). Replies arrive in the account's inbox.

The server's address is never committed: the repository is public, and Cloudflare keeps the server's address
hidden. A letter to a council whose site refuses or doesn't answer the server says `[the server's IP address, as
given in the letter sent]` instead (the script writes it so, and `tests/test_outreach.py` fails if an address is
committed); replace that in the email when sending, never in the repository. For the letter for post, put the
address in before printing it.

A council that agrees by adding "User-agent: WhereCouncilsStand / Allow: /" to its robots.txt is read at the next
load (`sources/robots.py` checks rules under that name). One that agrees by email, leaving robots.txt as it is,
needs its permission recorded in the registry before it is read.

Councils that publish no email address get a letter for post instead, in the batch's `post/` folder. Print it, sign it
and post it; it asks for a reply by email.
