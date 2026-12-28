# Product discovery protocol 01

This protocol precedes the run. Core remains unchanged. No network, language
model, real user data, external writes or production acceptance.

Question: when the executor changes, a dependency changes or an effect is
uncertain, what does the next person need in order to take a defensible action?

Alternatives to keep alive: a checklist for stable, cheap work, full validation
before handoff, a reusable decision view on the existing ledger, or a dedicated
orchestration service. Do not infer a willingness to use a new app from these tests.

1. Enumerate three domains, each with 3 check outcomes, fresh/stale evidence,
   3 receipt states, 3 grants, 2 budget states and 2 owner states. Group by
   observations and compare the decisions possible within the same observation.
   Compute the minimum deterministic classification errors under *uniform*
   state weights. Include freely available status and a full-record control.
   An ambiguous display is a prompt to look deeper, never an intrinsic user error.
2. Use 1,000 reproducible after-change pairs per domain. Keep the same initial
   passing record across strategies. Change payloads, references, rules, owner
   eligibility or a note. Include no-change and combined changes. Score false
   acceptance, false blocks, and check invocations against a fresh evaluation.
   Compare a frozen checklist, artifact-only recheck, full recheck, declared
   dependencies and a missing dependency. Include actual-read tracking and a
   negative control with an invisible external input. No claim about real
   semantic accuracy or speed. Check invocations need not have equal cost.
3. Kill a synthetic sender at multiple boundaries before and after a local
   append. Compare retry, hold, receipt lookup and receiver idempotency. Inspect
   the count of actual effects, outstanding reservations, paid cost and closure.
   Failed or empty lookups do not prove that a delayed write cannot arrive.
4. Only adopt automatic reuse in a closed test domain if decisions agree with
   full validation and repeated checks decrease. Any mismatch with unknown
   dependencies forces a more conservative product boundary. No external
   action may be inferred from a ready result. Require an explicit decision
   for unknown outcomes, scope changes and unsupported facts.
5. Validate a product interaction in narrow and wide layouts. No claims about
   usability, time saved, product-market fit or real operator demand without
   a separate blinded human evaluation. If cheap full validation does as well,
   keep it. If stable, single-step work needs no special host, say so.
