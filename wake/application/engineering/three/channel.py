"""Bounded request/reply channels to trusted local children used by the experiments."""

import multiprocessing
from contextlib import contextmanager


class Channel:
    def __init__(self, process, pipe):
        self.process = process
        self.pipe = pipe

    def take(self):
        if not self.pipe.poll(90):
            raise TimeoutError("child did not respond")
        return self.pipe.recv()

    def ask(self, *args):
        self.pipe.send(args)
        return self.take()

    def expect_exit(self, code):
        self.process.join(90)
        if self.process.exitcode != code:
            raise RuntimeError("unexpected child termination")


@contextmanager
def child(target, *args):
    ctx = multiprocessing.get_context("spawn")
    host, peer = ctx.Pipe()
    process = ctx.Process(target=target, args=(peer, *args))
    process.start()
    peer.close()
    ch = Channel(process, host)
    try:
        yield ch
        if process.is_alive():
            host.send(None)
            ch.expect_exit(0)
        elif process.exitcode not in (0, 71, 72, 73):
            raise RuntimeError("failed child")
    finally:
        if process.is_alive():
            process.kill()
        process.join(30)
        host.close()
        process.close()
