# Agent Core

**English** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md) · [Español](README.es.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

Make work survive a conversation, and give the next person enough evidence to examine earlier decisions.

Agent Core combines a local SQLite execution ledger for trusted workers with reproducible research and practical handoff/audit tools. The ledger tracks claims, reservations, settlement and unresolved outcomes; Agent Room exchanges explicitly submitted work and review receipts between independently configured clients.

The research uses synthetic environments. The host remains responsible for scheduling, authorization and verification of external effects. Start with the offline examples below.

## Documentation

This page is a localized project introduction. Follow the links for the detailed technical documentation.

- [Execution ledger](LEDGER.md)
- [Agent Room](agentroom/README.md)
- [Paired-work audit](BALANCE.md)
- [Research](RESEARCH.md)
- [Roadmap](ROADMAP.md)
- [Detailed Chinese guide](README.zh-CN.md)

## Try it locally

```sh
python3 -B demo.py
python3 -B -m unittest -v test_agent_core
python3 -B -m corework balance-demo
python3 -B -m agentroom demo
```

These examples use local synthetic data. The ledger stores request and receipt text in SQLite; keep the database private and exclude credentials. Research programs are not launched by importing the ledger. See the [full research index](RESEARCH.md) and [Apache 2.0 license](LICENSE).
