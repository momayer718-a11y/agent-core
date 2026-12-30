"""One finite FIFO capture. Never called by replay or offline verification."""

import multiprocessing
import os
import struct
from unittest import TestCase

FRAME = struct.Struct(">HBH")
T = TestCase()


def packet(i, role):
    return i, role, (5+i % 12)*(2+role)


def supply(output, barrier, role):
    with output:
        fd = output.fileno()
        T.assertLessEqual(FRAME.size, os.fpathconf(fd, "PC_PIPE_BUF"))
        for i in range(384):
            payload = FRAME.pack(*packet(i, role))
            barrier.wait()
            T.assertEqual(os.write(fd, payload), FRAME.size)
            barrier.wait()


def capture(received):
    """Call received on each full epoch before deciding whether to accept it."""
    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(5, timeout=60)
    reader, output = context.Pipe(duplex=False)
    children = []
    records = []
    try:
        for r in range(4):
            child = context.Process(target=supply, args=(output, barrier, r))
            child.start()
            children.append(child)
        output.close()
        for block in range(32):
            word = ""
            log = []
            for j in range(12):
                i = block*12+j
                barrier.wait()
                barrier.wait()
                raw = b""
                while len(raw) < 4*FRAME.size:
                    T.assertTrue(reader.poll(60))
                    part = os.read(reader.fileno(), 4*FRAME.size-len(raw))
                    T.assertTrue(part)
                    raw += part
                frames = list(FRAME.iter_unpack(raw))
                received(frames)
                T.assertEqual(sorted(frames), [packet(i, r) for r in range(4)])
                digits = [frame[1] for frame in frames]
                word += str(sum(1 << p for p in digits[:digits.index(3)]))
                log.append(frames)
            records.append(dict(word=word, frames=log))
        for child in children:
            child.join(60)
            T.assertEqual(child.exitcode, 0)
        T.assertTrue(reader.poll(60))
        T.assertFalse(os.read(reader.fileno(), 1))
    finally:
        for child in children:
            if child.is_alive():
                child.kill()
            child.join(10)
            child.close()
        reader.close()
        output.close()
    return records
