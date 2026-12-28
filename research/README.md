# What did an attempt contribute?

This local study starts with two questions. What observation could change
the next action? Which parts of that observation must survive a restart or
retraction? A workflow backend, a token target and a public SDK can wait.

## Reproduce

Run from the repository root. The default meter counts JSON characters.
The small SQLite demonstration stores synthetic character costs in a
temporary directory and records zero provider tokens.

```sh
python3 -B -m unittest -q
python3 -B -m research.host
python3 -B -m research.experiments --trace 93
python3 -B -m research.experiments --missing
python3 -B -m research.stress
```

For the measured message lengths, use Python 3.12 in an isolated environment.
The optional tokenizer fetches its public vocabulary on first use. No model,
production endpoint, external worker or user data is involved.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install tiktoken==0.14.0
.venv/bin/python -m research.experiments --meter o200k_base
.venv/bin/python -m research.experiments --meter o200k_base --missing
.venv/bin/python -m research.stress --meter o200k_base
```

The meter counts serialized worker context and output separately. It
excludes transport, hidden reasoning, verifier, metadata and tool costs.
Counts are lengths of simulated messages, never actual provider charges.
The panel uses an injected error model. It has no real model prompts.

## From a decision to an execution attempt

1. Specify the question, target version, required scope and a deterministic
   test for an acceptable answer. Reject empty or inconsistent coverage.
2. Derive a next action, its purpose and expected observation from receipts.
   Send only the relevant view to the worker. A changed sampling plan can
   justify another attempt with the same input.
3. Bind the request and settle usage independently of semantic acceptance.
   Unknown attempts block resubmission. An invalid answer still costs resources.
4. Replay verified observations. A match needs a witness. A negative claim
   requires the entire committed range in this closed domain. A failed
   program test can be the reason the following attempt succeeds.
5. Treat compact context as a view. Retain the source evidence needed to
   reconstruct the view if a fact is withdrawn, subject to retention policy.

The original Store remains unchanged. LocalStudy is a serial adapter that
reads the private ledger schema and derives application state on replay.
Its problem contract is immutable. A changed contract requires a new batch.
It is a laboratory harness with tiny bounded JSON outputs, no external
permissions, no migration support and no concurrent coordinator guarantee.
The repair verifier has privileged access to a hidden threshold. The catalog
uses trusted per-row digests and a finite dictionary. Real semantic work
would need separate validation. Replaying every prefix has quadratic cost.

## Paired controls

- Repair every threshold in 1..128 with at most eight proposals. A verifier
  enumerates the finite domain. Compare retries, a different candidate stream,
  last feedback, all feedback and exact interval bounds. An intervention
  hides one failed test from later proposals without refunding the call.
  Revocation removes one observation from each prefix and compares replay
  to retaining only the strongest active bounds.
- Search 1,000 synthetic catalogs of 32 triples, 200 with one match.
  Half of the matches use alternate words in all fields. Rank by token overlap.
  Compare one page, four repeats, deferral, accumulating history, new pages
  and full context. Missing mode removes four records before ranking, with
  the original manifest pinned. A witness can still be checked in isolation.
- Inject 20% per-voter error. Hold the first vote fixed and vary shared
  errors. Count corrections and regressions separately. Voting is a prediction,
  not authorization. The scaling arrays report misses, pending, message units,
  peak input and local-only rows respectively. Each frontier pair reports
  successes and total units at a given horizon.

## Reference run

Python 3.12, seed 718, o200k_base. All 128 programs were verified by either
full history (28,627 units) or the interval projection (24,087). The last
test alone verified 22. Hiding one test delayed 642 of 649 runs and timed
out seven at the eight-attempt limit. In 612 of 2,074 revocations the two
active bounds alone lost earlier valid constraints.

| Search policy | Message units | Missed duplicates | Pending | Unsupported clearances |
|---|---:|---:|---:|---:|
| First page | 84,708 | 95 | 0 | 895 |
| Repeat first | 312,000 | 95 | 0 | 895 |
| Defer on no match | 84,708 | 0 | 895 | 0 |
| Append history | 663,968 | 0 | 0 | 0 |
| Fresh pages | 308,010 | 0 | 0 | 0 |
| Full catalog | 265,375 | 0 | 0 | 0 |

The local finite dictionary also solves these cases with no message exchanges.
The research question concerns information flow under constraints, not
whether a language model should be used for a dictionary lookup.

## Related work

- [Counterexample-guided synthesis](https://people.csail.mit.edu/asolar/papers/Solar-Lezama09.pdf)
- [Skyframe dependency tracking](https://bazel.build/reference/skyframe)
- [Scaling test-time compute](https://arxiv.org/abs/2408.03314)
- [Limits of self-correction](https://arxiv.org/abs/2406.01297)
