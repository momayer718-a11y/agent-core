# Agent Core · Capability Inheritance

**一个 Agent 发明的方法，能成为下一个 Agent 发明新方法的起点吗？**

We handed working methods from one author to the next. A conflict detector became part of a cancellation planner. Later authors built a touring optimizer, an irreversible schedule and a way to decide whom to ask about uncertain prices. Every handoff has a counterexample or a way to test what it contributed.

[中文实验记录](inheritance/README.md) · [Five generations / 五代实验与数据](inheritance/relay/README.md) · [Previous study](invention/README.md) · [Main branch](https://github.com/momayer718-a11y/agent-core/tree/main)

## Try the handoff

Use CPython 3.12 or 3.14 and the standard library from the repository root. Runs use synthetic data and temporary SQLite stores.

```sh
python3 -B -m inheritance.demo
python3 -B -m inheritance.relay.quotes
python3 -B -m inheritance.transfer
```

第一个演示重开一项任务，撤回祖先能力，再切换到另一条单独验收过的路线。第二个演示把排期变成核价策略。第三个演示把依赖关系交给空白数据库，在接收方重新验收和授权。

## Five generations

| Given a way to… | A later author worked out how to… |
|---|---|
| [Ask whether a lineup fails](invention/GOAL.txt) | [Find every minimal conflict](invention/methods/oak.py) |
| Find conflicts in one venue | [Return all least-cost cancellations](inheritance/relay/repair.py) |
| Repair a single lineup | [Meet a threshold across venues](inheritance/relay/successor.py) |
| Optimize each threshold separately | [Plan ahead when cancellations cannot be undone](inheritance/relay/extension.py) |
| Make a binding plan for a known set of prices | [Choose the next price to check under uncertainty](inheritance/relay/pricing.py) |

**The most revealing test** uses [two worlds](inheritance/relay/paths.py) with identical first answers and the same 25 individual observations. They need different schedules. The fourth author’s program asks what would happen if a particular performer had to stay. That new question separates the two worlds.

An [independent audit](inheritance/relay/audit.py) matched 22,328 small synthetic scheduling cases. In 3,775 cases all four generations actually ran. On 240 fresh pricing cases, adaptive questions strictly improved on the best fixed question set in seven. In 130 cases no price question was needed. The numbers describe these fixtures only.

Other experiments cover [rule changes in support tickets](inheritance/retention/README.md) and [inheriting a program across four lamp controllers](inheritance/search/README.md). Both include cases where inheritance makes the result worse.

## Replay and boundaries

```sh
python3 -B -m unittest -q
python3 -B -m inheritance.reproduce
python3 -B -m invention.reproduce
```

Independent agents authored the programs during the study. Replay runs reviewed code without calling a model. The host supplies interfaces, limited assumptions and acceptance checks. A [recipe](inheritance/catalog.py) pins locally installed implementations and dependencies. It conveys no rights. A recipient has to have the matching code, review it locally and grant a new job. Disconnected installations do not share revocations. A source that silently violates an assumption can still lead to a wrong decision.

This is an offline research branch for trusted local workers. It provides no isolation for untrusted code or production integrations. The original execution ledger is unchanged.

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
