"""One synthetic callback per installed provider. No lookup, rebinding or fallback."""

from agent_core import Halt

from . import desk

# Exact reviewed recipes. The short codes in the frozen authors are local aliases.
QUOTES = "c15942ae5017568c8f871e7ccaf16c30b7ba6934c1ba9bfbb59d10bcb7a65655"
LARCH = "be6dddbe5de2f0c4dbfcb2ba38e347d34799d637c83f0b8a5edf0738c3782118"


def historical(code, body, parent):
    if code != QUOTES[:10]:
        raise Halt("wrong desk alias")
    return desk.run(desk.LEGACY, parent, desk.issued(body, desk.scenes()))


def weighted(code, body, parent):
    if code != LARCH[:10]:
        raise Halt("wrong desk alias")
    return desk.run(desk.NEW, parent, desk.issued(body, desk.scenes()))
