"""The four-station holdout. Run after the development freeze."""

import json
from experiment import suite

if __name__ == "__main__":
    print(json.dumps(suite(4), sort_keys=True, indent=2))
