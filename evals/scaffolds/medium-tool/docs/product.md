# Product: Lab sample search

## Purpose

Lab members lose time finding samples in a shared spreadsheet. This tool searches it.

## Users

Members of one lab, on the lab network. No sign-in.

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
