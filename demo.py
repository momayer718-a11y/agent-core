"""A local worker with a synthetic cost. No network access."""

from tempfile import TemporaryDirectory

from agent_core import Store, sha

SPEC = {"budget": 10, "timeout": 60, "concurrency": 2, "roles": {"count": "reader"}}
REQUEST = {
    "slot": "doc-1",
    "stage": "count",
    "revision": 1,
    "page": 0,
    "text": "One small example",
}


def work(attempt, request):
    return {
        "attempt": attempt,
        "input": sha(request),
        "model": "local",
        "cost": 2,
        "input_tokens": 0,
        "output_tokens": 0,
        "output": len(request["text"].split()),
    }


def main():
    with TemporaryDirectory() as root:
        store = Store(root)
        store.create("demo", SPEC)
        store.change("demo", "start")
        attempt, _ = store.claim("demo", SPEC, REQUEST, "local", 4)
        print("Reserved", store.get("demo")["held"])
        store.settle("demo", attempt, work(attempt, REQUEST))
        _, cached = Store(root).claim("demo", SPEC, REQUEST, "local", 4)
        store.change("demo", "finish")
        print("Cached word count", cached)
        print("Final cost", store.get("demo")["used"])


if __name__ == "__main__":
    main()
