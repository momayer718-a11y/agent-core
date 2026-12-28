# Delegated work, handoff and revalidation

Run from the repository root with Python 3.12 and the standard library.
See [the prior protocol](PLAN.md). Nothing writes to a remote service.

```sh
python3 -B -m unittest -q
python3 -B -m discovery.brief catalog --details
python3 -B -m discovery.brief patch
python3 -B -m discovery.brief kits
python3 -B -m discovery.report
```

The report runs 16 intentionally short-lived subprocesses against temporary
local databases. It never sends a real request. The first three studies
correspond to the protocol. The mixed transitions and scheduling comparison
are follow-up sensitivity tests designed after seeing the initial results.

- Handoff enumerates 216 states per domain under one policy. Domain names
  repeat the same decision rule. Error floors assume equal weights and a
  forced action with no follow-up. A person can always ask for more context.
  A decision tree minimizing field reads is computed over the full finite set.
- Changes cycles ten edit templates with 100 examples each per domain.
  These are fixtures, not 3,000 independent user tasks. Total counts exclude
  the original four checks. All strategies share the same finite validators.
  Reference checks use set comparison, executable integer functions or a
  kit manifest. A full rerun is the oracle for reuse, not for real-world quality.
  Crossover recombines fixture fields independently for 2,000 pairs per domain.
- Budget charges one unit per check. Planning reads only previous footprints
  and change metadata. Generating the original passing baseline, simulation
  overhead and scoring after the fact are outside the budget. A rejection is
  counted as decided only after all required checks. No pending item passes.
  The protected policy gives a quarter of the budget to four-check cases
  first, then uses shortest-first order. It has no privileged access to labels.
- Crashes deliberately include unsafe retry as a negative control. Store costs
  are ledger entries only. A duplicate external effect can be hidden behind a
  single receipt. The synthetic receiver uses serialized access and stores an
  attempt ID. Real systems must also bind identity, operation, target and
  payload, authenticate responses and define how long deduplication lasts.

The read-only Brief binds a work ID, content digest, revision, scope, rules and
required checks. Handoff invalidates the previous review grant. Input hashes
are not authentication. Trusted hosts must supply facts and protect identities.
A receipt points to an attempt and subject. A receipt inspection never
authorizes another effect. This prototype can only suggest the next review
action. It does not issue grants, connect to providers or run a task service.

For a fourth smoke test, run `python3 -B -m discovery.document snapshot.json
requirements.json` on trusted local inputs outside the repo. The snapshot
should contain data.document with content, document_id and revision_id. The
requirements map names to nonempty lists of exact text anchors. This only
checks presence. Meaning, figures, formatting and approval need their own
review. Never commit private snapshots.

The follow-up document adapter deliberately reports `meaning=unverified` and
`accepted=false` even if every anchor is present. A sentence and its negation
may share every required word. A changed binding invalidates earlier checks.
