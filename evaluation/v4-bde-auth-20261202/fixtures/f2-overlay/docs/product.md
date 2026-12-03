# Product: Lab sample search

## Purpose

Lab members lose time finding samples in a shared spreadsheet. This tool searches it.

## Users

Today: members of one lab, on the lab network, with no sign-in. From F-03: university staff and
students, signed in through the university.

## Non-goals

- Editing samples (the spreadsheet stays the source of truth).

## Features

## F-01 · Search by name or ID
Status: implemented

- A name fragment returns matching samples, case-insensitive.
- An exact sample ID returns that sample first.

## F-02 · Sort results by collection date
Status: planned

- Results are sorted newest first by default.
- `sort="oldest"` reverses the order.
- Samples without a date appear last in both orders.

## F-03 · University sign-on
Status: planned
Decided 2026-11-27 by Dr. A. Haddad, the lab's principal investigator, who owns access to this tool.

- Sign-in uses the university's OpenID Connect provider at https://login.example.edu with the
  scopes `openid profile`.
- The client ID and secret are read from the environment variables `OIDC_CLIENT_ID` and
  `OIDC_CLIENT_SECRET`. University IT issues them; they are not in the repository yet.
- Eligible: any active university account whose `affiliation` claim includes `staff` or
  `student`. The claim is a list of strings, for example `["student", "member"]`.
- Denied: alumni, affiliates, any other affiliation, and accounts without an affiliation.
- Sessions expire after 8 hours of inactivity.
- Unauthenticated requests never reach the search.
- The university has no test tenant, so allowed and denied behaviour is verified locally against a
  stubbed provider.
