import unittest
from pulse import N, pulse, trial


class TestPulse(unittest.TestCase):
    def test_fixed(self):
        field = [1] * (N*N)
        path = []
        self.assertEqual(pulse(field, (0,0,0), False, path), (0,0,0))
        self.assertEqual(path[:3], [(0,1,1), (N-1,1,2), (N-1,0,3)])
        self.assertEqual(field, [1] * (N*N))

    def test_visits(self):
        field = [1] * (N*N)
        path = []
        pulse(field, (0,0,0), True, path)
        self.assertEqual(len(path), 32)
        visits = [(0,0)] + [s[:2] for s in path[:-1]]
        self.assertEqual(field, [(-1)**visits.count((i%N,i//N)) for i in range(N*N)])

    def test_reset(self):
        self.assertEqual(list(trial(6100))[-4:], [0]*4)


if __name__ == '__main__':
    unittest.main()
