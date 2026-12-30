"""Collect one finite sample from a real FIFO. Offline verification never calls capture."""

import multiprocessing
import os
import struct
from unittest import TestCase

T = TestCase()
FRAME = struct.Struct(">BBI")


def piece(index, role):
    # Two unrelated synthetic records with ordinary, equal-sized payloads.
    body = sum((j+1)*((index+19*role+j) % 251) for j in range(32))
    return FRAME.pack(index, role, body)


def producer(pipe, gate, role):
    with pipe:
        fd = pipe.fileno()
        T.assertLessEqual(FRAME.size, os.fpathconf(fd, "PC_PIPE_BUF"))
        for index in range(160):
            record = piece(index, role)
            gate.wait()
            T.assertEqual(os.write(fd, record), len(record))
            gate.wait()


def capture():
    """Both producers are ready before each merge. The FIFO supplies the order."""
    context = multiprocessing.get_context("spawn")
    gate = context.Barrier(3, timeout=60)
    read, write = context.Pipe(duplex=False)
    children = []
    samples = []
    try:
        for role in range(2):
            child = context.Process(target=producer, args=(write, gate, role))
            child.start()
            children.append(child)
        write.close()
        for group in range(32):
            pairs = []
            advances = ""
            for wave in range(5):
                index = 5*group+wave
                gate.wait()
                gate.wait()
                content = b""
                while len(content) < 2*FRAME.size:
                    T.assertTrue(read.poll(60))
                    part = os.read(read.fileno(), 2*FRAME.size-len(content))
                    T.assertTrue(part)
                    content += part
                pair = list(FRAME.iter_unpack(content))
                T.assertEqual(sorted(pair), [FRAME.unpack(piece(index, role)) for role in (0, 1)])
                pairs.append(pair)
                advances += "1" if pair[0][1] == 0 else "0"
            samples.append(dict(frames=pairs, advances=advances))
        for child in children:
            child.join(60)
            T.assertEqual(child.exitcode, 0)
        T.assertTrue(read.poll(60))
        T.assertEqual(os.read(read.fileno(), 1), b"")
    finally:
        for child in children:
            if child.is_alive():
                child.kill()
            child.join(10)
            child.close()
        read.close()
        write.close()
    return samples
