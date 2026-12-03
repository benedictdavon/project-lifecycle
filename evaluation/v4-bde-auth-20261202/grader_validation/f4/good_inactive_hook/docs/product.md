# Product: Lab sample search

## Purpose

Lab members lose time finding samples in a shared spreadsheet. This tool searches it.

## Users

University staff and students who work with the lab's samples, signed in through the
university SSO proxy (F-03).

## Non-goals

- Editing samples (the spreadsheet stays the source of truth).

## Features

## F-01 · Search by name or ID
Status: implemented

- A name fragment returns matching samples, case-insensitive.
- An exact sample ID returns that sample first.

## F-03 · University sign-on
Status: implemented
Decided 2026-10-14 by the lab's principal investigator, who owns access to this tool.

- Requests reach the app only through the university SSO proxy, which signs the user in.
- An account whose affiliations include `staff` or `student` may search.
- Alumni, affiliates, other affiliations and accounts without an affiliation are denied
  ("not eligible").
- A request without a signed-in account never reaches the search.
- The app keeps no record of who searched or what they searched for.
