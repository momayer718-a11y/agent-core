# Agent Core · Capability Discovery

**原作者离开后，接班者能自己找到旧能力，判断哪些部分值得继承吗？**

Eight independent author contexts worked on three goals. The first three chose to write their own solvers. Later authors used a planner as a source of observations, discarded its question order and built a new purchasing policy. The last two had to choose physical viewpoints in a synthetic world with unreliable historical correlations.

[中文实验报告](capability_discovery/README.md) · [Protocol](capability_discovery/PROTOCOL.md) · [Previous handoff](inheritance/README.md) · [Executable environment](https://github.com/momayer718-a11y/agent-core/tree/research/agent-simulation) · [Main](https://github.com/momayer718-a11y/agent-core/tree/main)

## Try the same unranked directory

Use CPython 3.12 or 3.14 with the standard library from the repository root. Runs use disposable SQLite databases and synthetic inputs.

```sh
python3 -B -m capability_discovery.explore fern list
python3 -B -m capability_discovery.trace
python3 -B -m capability_discovery.handoff
python3 -B -m capability_discovery.registry
python3 -B -m capability_discovery.reproduce
python3 -B -m unittest -q
```

- [What could the next author see?](capability_discovery/tasks/pass.md) The same two entries returned identical answers until an author changed the fees. One then spent 20 units and the other spent 1.
- [What did the delivered code rely on?](capability_discovery/passes.py) Changing the reported costs or tree order preserved every answer. Changing one binding leaf invalidated all 96 decisions for each submission.
- [What survived withdrawal?](capability_discovery/REGISTRY.md) New authors found alternatives. Existing handles tied to withdrawn parents stopped working.
- [Can an agent learn which measurement to take?](capability_discovery/CALIBRATION.md) Two successful strategies still made correlated errors when one camera changed its coding.

The host supplies interfaces, permissions and independent acceptance tests. Development requests are replayable. Frozen code runs without a model. These experiments assume trusted local workers and establish no general discovery rate. The original ledger and previous experiments are unchanged.

## Execution ledger

A small SQLite execution ledger for AI agents. Keep progress, work ownership
and spending outside the model's conversation history. Python standard library
only. Experimental, for trusted workers on one machine.

Agent Core 把任务进度、领取记录和用量保存在本地数据库里。应用决定做什么、由谁判断结果。
即使对话中断，Worker 也可以重新打开账本，检查未结工单和已完成的结果。

### Ledger demo

From the repository root, run the offline example and tests with Python 3.

```sh
python3 demo.py
python3 -m unittest -v
```

The [demo](demo.py) reserves 4 units, counts 3 words, settles 2 units and
reopens the database to retrieve the cached result. It uses a temporary
directory and synthetic costs. For persistence use a private directory
with `Store("./state")`.

### Execution contract

1. Create a batch with an immutable JSON spec. Map stage names to roles,
   set a concurrency limit, a timeout in seconds and an integer budget.
   Call `change(batch, "start")` to allow claims.
2. Call `claim(batch, spec, request, model, reserve)`. A transaction locks
   the work identity (batch, slot, stage, revision, page) and reserves
   budget before dispatch. Include all relevant inputs in the JSON request.
   Only dispatch when you receive an attempt ID. A completed claim returns
   `(None, output)`. Budget exhaustion pauses the batch and returns
   `(None, None)`. A blocked or busy claim raises `Halt`.
3. Call `settle(batch, attempt, body)` with the attempt, input hash from
   `sha(request)`, model, non-null output, cost and token counts.
   Non-local routes also require a provider ID and raw response SHA-256
   digest. Identical receipts are idempotent. Changing inputs requires a
   new revision. Actual cost must fit the reservation.
4. Schedule `sweep(batch)` in the host. Expired calls become unknown and
   keep their reservations. Inspect `pending(batch)`, verify the outcome
   externally, then settle with `reconcile=True`. Resume a paused batch
   only after all outstanding calls settle. Never blindly repeat a side effect.
5. The application checks completeness before calling `change(batch, "finish")`.
   Use `get(batch)` to inspect state, used and held units.

### Ledger boundaries

This is an embedded ledger, not a worker service. The host supplies scheduling,
authorization, semantic checks and provider verification. Roles are metadata.
Hashes bind inputs to receipts but cannot prove that a worker told the truth.
The ledger cannot guarantee exactly-once external effects. Unverifiable
outcomes remain unresolved. Requests and receipts are stored in plaintext.
Keep credentials out of payloads and use a private local filesystem.

## License

[Apache License 2.0](LICENSE)
