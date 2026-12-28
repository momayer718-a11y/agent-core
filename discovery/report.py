"""Reproduce the study on this machine. Artifacts stay off the working tree."""

import json

from discovery import budget, crashes, handoff, revalidate

if __name__ == "__main__":
    print(
        json.dumps(
            {
                "handoff": handoff.study(),
                "changes": revalidate.study(),
                "crossover": revalidate.crossover(),
                "budget": budget.study(),
                "crashes": crashes.study(),
            },
            indent=2,
            sort_keys=True,
        )
    )
