"""Freeze normal old tables before the workload changes."""

import json
from experiment import old_tables

if __name__ == "__main__":
    print(json.dumps(old_tables(), indent=2, sort_keys=True))
