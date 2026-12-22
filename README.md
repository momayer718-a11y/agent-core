# Agent Core · Method Invention

**Can an agent learn how to solve an unfamiliar problem when given a goal and no procedure?**

给 Agent 一个目标，让它自己提出问题、试验方法、寻找反例。旧工具丢失了关键信息时，它能否证明缺口，提出一项新的计算，并在获得授权后验证它？

[中文研究记录](invention/README.md) · [Independent trials / 独立盲测](invention/signal/README.md) · [Ledger on main](https://github.com/momayer718-a11y/agent-core/tree/main)

This research branch builds on the existing SQLite ledger. The host fixes the goal, permitted operations and acceptance criteria. Workers can propose a method after the job starts, collect observations and challenge a previous answer. A separate checker scores the result. A request for a new operation still needs a matching grant.

## Run the experiment

从仓库根目录运行下方命令。对比输出中的 `denied` 和 `accepted`，可以看到同一项计算请求在两种授权下如何改变结果。`falsified` 保留了新规则推翻原方法的例子。

Use the Python standard library. We tested CPython 3.12 and 3.14. From the repository root, run

```sh
python3 -B -m invention.mission
```

The goal is to identify support tickets that missed a ten-minute first response. The simulated data owner initially returns just one bit per bot message. The learner constructs five examples showing why that view cannot preserve a particular relationship between messages. It proposes a calculation over the whole ticket and asks the owner to run it.

| JSON key | What to look for | Correct | Wrong | Unresolved |
|---|---|---:|---:|---:|
| `ordinary` | A per-message rule suffices | 1,730 | 0 | 0 |
| `denied` | The new calculation is refused | 706 | 0 | 1,024 |
| `accepted` | The owner approves that calculation | 1,730 | 0 | 0 |
| `transfer` | The same expression is tested on new tickets | 2,048 | 0 | 0 |
| `falsified` | An unseen exception defeats the learned rule | 1,866 | 182 | 0 |

Compare `requested`, `granted` and `executed`. Each run reopens its ledger and checks that replay adds zero observation charges. A sample pass applies only to the tested cases.

## Explore the evidence

| Question | Entry point |
|---|---|
| What can a worker propose after a job starts? | [Host contract](invention/host.py) and [the end-to-end example](invention/mission.py) |
| Can a single counterexample change a method? | [Independent first-response proposals and revisions](invention/field/README.md) |
| Which observations fail when order matters? | [Eight held-out policies](invention/signal/README.md) and [post-test diagnosis](invention/signal/diagnosis.py) |
| How can a checker establish that no conflict was missed? | [Rehearsal protocol](invention/PROTOCOL.md) and [coverage checker](invention/proof.py) |
| Can a rejected method contribute a useful subprogram? | [Arithmetic synthesis](invention/instrument/README.md) and [regression study](invention/instrument/FOLLOWUP.md) |

```sh
python3 -B -m invention.session
python3 -B -m unittest -q
python3 -B -m invention.reproduce
```

The last command reruns [18 reports](invention/reproduce.py) and checks their [expected digests](invention/expected.json). Floating-point results can depend on the runtime. Investigate changed reports before updating any reference.

**Scope.** The tasks, supervisor and approvals are synthetic. Independent agents wrote candidate programs during the study. The commands rerun reviewed Python and finite search procedures offline, with no model or service credentials. The environment, expression languages and evaluation rules are supplied. These trials do not establish open-ended invention from arbitrary natural language or safe execution of untrusted code.

本分支保留了实验各阶段的提交顺序，便于核对出题、提交方案和验收的先后。运行示例不会调用模型、联系真实主管或改动生产系统。执行账本的接口说明见下文。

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
