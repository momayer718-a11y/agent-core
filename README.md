# Agent Core · 无记忆的世界

[五代逐次记录与当前结果](loam/live/README.md) · [只留下采空处的对照](canopy/README.md)

**前一代的算式消失后，它改变过的环境能让下一代重新写出它吗？**

[算式图录 · 900 次访问，1,353 条有效数值程序](atlas/README.md)

[002 · 采集者离开以后，土地能否使一种采法回来？](loam/PLAN.md)

[按世界查阅六组试验、反例及代码](fieldnotes/README.md) · [研究记录 001 · m3 的诞生、两次调用和一次独立重现](fieldnotes/001-m3.md)

本分支从 `7940700` 分出。材料只含离线合成实验和经过筛选的分析。旧实验与新对照分别报告。

---

# Agent Core · What survives when agents leave?

**前任离开，不交接聊天记录。下一位只拿到目标，能找出前人发明的工具，并知道什么时候该推翻它吗？**

We ran 15 consecutive shifts in a persistent five-site scheduling world, plus 15 comparison trials. The participants received a goal, an entry point and their permissions. They shared ordinary files, published real local records and left behind ways to solve, verify and coordinate the work. A later verifier accepted a damaged input and rejected its complete version. That failure is reproducible.

[十五代实验与关键反例](generations/README.md) · [Run a local world](generations/OPERATOR.md) · [Experiment design](generations/DESIGN.md) · [Ledger on main](https://github.com/momayer718-a11y/agent-core/tree/main)

```sh
python3 -B -m generations
python3 -B -m unittest -q
python3 -B -m generations.reproduce
```

The first command replays recorded operations on fresh SQLite databases and checks all 150 new local publications. The full check also runs selected, reviewed workshop programs in temporary directories and tests them on unseen orders. It uses CPython 3.12 or 3.14 on macOS, with the standard library only. Replaying the experiment makes no model calls. Fresh participants could choose different actions.

## Earlier experiment · An executable environment for agents

**数据库复制得一模一样，为什么同一个动作在一边生成一份文件，在另一边生成两份？**

An editor takes over five timed-out publications. Real SQLite transactions, live processes and independent readers determine what happens next. A second author receives only the resulting files and uses them to make a staffing decision. A deliberately stale delivery exposes the difference between a consistent answer and the requested result.

[中文实验报告与失败记录](rehearsal/README.md) · [Planning experiment](rehearsal/PLANNING.md) · [Ledger on main](https://github.com/momayer718-a11y/agent-core/tree/main)

### Run the earlier experiment

From the repository root on macOS with CPython 3.12 or 3.14, run the following commands. The experiment uses the standard library, POSIX file locks, hard links and local SQLite WAL. It starts and stops its own child processes in disposable directories. No model access or outside service is required.

```sh
python3 -B -m rehearsal
python3 -B -m rehearsal.reproduce
python3 -B -m unittest -q
```

- [Two copies, different futures](rehearsal/forks.py) — a live writer survives outside a database backup.
- [A fresh operator](rehearsal/GOAL.md) — the operator saw ordinary commands and a delivery goal. [Recorded observations](rehearsal/pilot.json) can be replayed against fresh processes.
- [A later counterexample](rehearsal/issuance.py) — checking for a writer too early can miss a request. Test a single-use grant at the destination.
- [Two independent roles](rehearsal/chain.py) — five identical but outdated bulletins pass a downstream check. Bind current deliveries to the original work orders and reconcile them.

The experiment uses synthetic scenarios and costs with actual local file and database operations. The research assumes trusted programs on one machine and makes no transfers to production. The execution ledger below is unchanged.

## Execution ledger

A small SQLite execution ledger for AI agents. Keep progress, work ownership
and spending outside the model's conversation history. Python standard library
only. Experimental, for trusted workers on one machine.

Agent Core 把任务进度、领取记录和用量保存在本地数据库里。应用决定做什么、由谁判断结果。
即使对话中断，Worker 也可以重新打开账本，检查未结工单和已完成的结果。

## Try it

From the repository root, run the offline example and tests with Python 3.

```sh
python3 demo.py
python3 -m unittest -v
```

The [demo](demo.py) reserves 4 units, counts 3 words, settles 2 units and
reopens the database to retrieve the cached result. It uses a temporary
directory and synthetic costs. For persistence use a private directory
with `Store("./state")`.

## Execution contract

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

## Boundaries

This is an embedded ledger, not a worker service. The host supplies scheduling,
authorization, semantic checks and provider verification. Roles are metadata.
Hashes bind inputs to receipts but cannot prove that a worker told the truth.
The ledger cannot guarantee exactly-once external effects. Unverifiable
outcomes remain unresolved. Requests and receipts are stored in plaintext.
Keep credentials out of payloads and use a private local filesystem.

## License

[Apache License 2.0](LICENSE)
