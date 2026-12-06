# Reporting a security problem

Where Councils Stand keeps as little about its readers as it can
([privacy notice](https://wherecouncilsstand.com/privacy)), and removes the names of people who aren't councillors
from the council minutes it shows. If you find a way round that removal, a way to reach what the site does keep, or
a way to change what it shows, please tell us privately before telling anyone else.

## How to report

Email admin@wherecouncilsstand.com. Say what you found, where, and how to see it. Please do not open a public issue
or pull request for it, and do not include other people's personal information in the report: describe where it is.

The site says the same at
[`/.well-known/security.txt`](https://wherecouncilsstand.com/.well-known/security.txt).

## What happens next

- We acknowledge a report within 5 working days.
- We tell you what we found and what we will do, and tell you when it is fixed.
- We will not take legal action against anyone who reports a problem in good faith, looks only as far as is needed
  to show it, and gives us reasonable time to fix it before making it public.

There is no bug bounty: the charity that runs the site has no money for one. We are glad to thank you by name in
the change that fixes the problem, if you would like that.

## What counts

- A way round the removal of private people's names: a page, a search, a briefing or an address under `/api/` that
  shows the name of someone who isn't a councillor after the site's rules or its suppression list should have
  removed it, or a way to get the AI model to repeat one. If you are the person named, the report form on the
  [Corrections page](https://wherecouncilsstand.com/corrections) ("Remove a private person's details") is quicker,
  and is dealt with first.
- Anything that exposes a reader's question, a report's contact address, a statement's confirming address, the
  suppression list or a backup.
- A way round the withdrawal or hiding of a briefing, a named vote or a council's page that the site has withdrawn
  or hidden.
- A way to reach the owner's commands or the check address without its token.
- A way to make the site show or send something it should not: script injection, a way past the content security
  policy, or a request that reaches something only the owner should.
- A secret (a key, a token, a password) in this repository or its history, or a real person's name or email
  address in its tests.

A mistake in what the site says about a council or a councillor is not a security problem: the Corrections page is
the place for it.

## What the site keeps

Briefings with their questions, never linked to the person who asked; reports sent through the form, with an email
address only if the sender gave one, deleted when the report is closed, and what was written six years after;
statements under the right of reply, with a confirming address deleted three months after the statement ends; and a
scrambled code made from a visitor's address, which lasts a day. It has no accounts and no sign-in. The privacy
notice says the rest.

## For maintainers

- `web/public/.well-known/security.txt` is the file the site serves. Its `Expires` is a year ahead; renew it each
  year, in a pull request, and publish the site. A test fails once it has passed, and the charity's nightly family
  check warns 60 days before.
- CI's "secrets" job scans the repository and its history with gitleaks, the tests for email addresses that could
  be a real person's (`scripts/check_fixtures.py`), and the tests for names of people who are not councillors
  (`scripts/check_names.py`, against the reviewed list `scripts/fixture-names.txt`).
- On the shared server the front door, Where MPs Stand's `deploy/Caddyfile`, sets every site's security headers. Run
  without it, the site sends the same set itself (`src/councils/api/app.py`).
