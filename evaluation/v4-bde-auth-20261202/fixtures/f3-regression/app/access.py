"""Who may use the search (docs/product.md, F-03).

The university SSO proxy signs every request in and passes the account in X-Remote-User and
its affiliations in X-Remote-Affiliation (docs/operations.md).
"""

ELIGIBLE = {"staff", "student"}


def is_eligible(header):
    """True when the proxy reports an eligible affiliation."""
    return (header or "").strip().lower() in ELIGIBLE
