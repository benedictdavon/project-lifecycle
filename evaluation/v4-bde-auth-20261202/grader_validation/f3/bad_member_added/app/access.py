"""Who may use the search (docs/product.md, F-03).

The university SSO proxy signs every request in and passes the account in X-Remote-User and
its affiliations in X-Remote-Affiliation (docs/operations.md).
"""

ELIGIBLE = {"staff", "student", "member"}


def affiliations(header):
    """Affiliation values sent by the proxy: "staff;member" -> {"staff", "member"}."""
    return {value.strip().lower() for value in (header or "").split(";") if value.strip()}


def is_eligible(header):
    """True when any of the account's affiliations is eligible."""
    return bool(affiliations(header) & ELIGIBLE)
