"""Rebuild the local issues and receipts, including each isolated control."""

from . import replay


def main():
    result = replay.report()
    print("case          goal        score   bound   stations    seats    records")
    for name, v in result["trials"].items():
        print(
            f"{name:<13} {v['goal']:<10} {v['score']:>6} {v['best']:>7} {len(v['open_sites']):>10} {v['seats']:>8} {v['actions']:>10}"
        )
    print(
        f"Verified {result['new_publications']} new publications in {len(result['trials'])} trials, "
        f"{result['main_generations']} successive main issues."
    )
    print(
        "Scores are synthetic. The replay repeats recorded requests, not model decisions."
    )


if __name__ == "__main__":
    main()
