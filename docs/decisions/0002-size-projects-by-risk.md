# 0002. Size projects by risk and responsibility, in three tiers

Status: accepted
Date: 2026-11-30

## Context

One-size workflows fail in both directions. Birgitta Böckeler (Thoughtworks) found that
spec-driven tools turned a small bug into several user stories and many acceptance criteria,
and produced more markdown to review than the code itself ([martinfowler.com][sdd]).
Practitioners reported similar overhead: one Spec Kit trial took 5 days against 3 without it
([Habr][habr]). Google's design-doc practice treats documentation as a cost to weigh against its
benefit, with short "mini" docs for small work ([Design Docs at Google][google]).

Size measured by code or audience is misleading. A 500-line campus tool with university sign-in
carries more risk than a large public portfolio site.

## Decision

Three sizes: small, medium, large. A project is large if it has an auth boundary, non-public
personal data, an organisation relying on it beyond a small group, or a planned handover. Medium means other
people actively use it. Public visibility alone is not a trigger. Size rises automatically when a
task introduces a trigger; only the user lowers it.

## Consequences

- A personal site needs only a goal and a definition of done.
- A small tool can become large in one task (adding sign-in), and the gate says so.
- Three tiers will misfit some projects; waivers are the escape hatch, not more tiers.

[sdd]: https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
[habr]: https://habr.com/en/articles/969836
[google]: https://www.industrialempathy.com/posts/design-docs-at-google/
