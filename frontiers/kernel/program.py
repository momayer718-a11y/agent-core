"""Host helper for tiny deterministic decision procedures, not arbitrary code.

A read of missing results returns a demand. Re-entry runs the pure function
from its beginning with the approved replies. No Python stack is persisted.
"""


class _Need(Exception):
    pass


def pulse(function, packet):
    answers = packet["answers"]

    def read(*keys):
        if not keys:
            raise ValueError("empty read")
        missing = list(dict.fromkeys(k for k in keys if k not in answers))
        if missing:
            raise _Need(missing)
        if len(keys) == 1:
            return answers[keys[0]]
        return tuple(answers[k] for k in keys)

    try:
        return {"answer": function(read, packet["context"])}
    except _Need as request:
        return {"need": request.args[0]}
