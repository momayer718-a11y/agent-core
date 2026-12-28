"""A short, live, offline run through the most revealing counterexamples."""

import json

from . import chain, forks, issuance, lifetime


def demo():
    copy = forks.experiment(recheck=False, unique=False)
    conditional = forks.experiment(recheck=True, unique=False)
    if copy["before"] != conditional["before"]:
        raise AssertionError("mismatched starting observation")
    return {
        "same_rows": copy["before"],
        "copies_in_rehearsal": copy["fork_files"],
        "copies_after_same_action": copy["live_files"],
        "copies_after_checking_actual_writers": conditional["live_files"],
        "earlier_than_any_registered_writer": issuance.study(),
        "change_after_receipt": lifetime.study(),
        "five_site_delivery": chain.study(),
    }


if __name__ == "__main__":
    print(json.dumps(demo(), sort_keys=True, indent=2))
