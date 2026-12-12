import os, tempfile, time, unittest
from collections import namedtuple
from jobpipe.guards import disk_ok, prune_logs

U = namedtuple("U", "total used free")
GB = 1024 ** 3


class GuardsTest(unittest.TestCase):
    def test_disk_ok_threshold(self):
        self.assertFalse(disk_ok(usage=lambda p: U(500 * GB, 491 * GB, 9 * GB)))
        self.assertTrue(disk_ok(usage=lambda p: U(500 * GB, 490 * GB, 10 * GB)))

    def test_prune_keeps_14_newest(self):
        with tempfile.TemporaryDirectory() as d:
            now = time.time()
            for i in range(16):
                p = os.path.join(d, f"f{i:02}.log")
                open(p, "w").write("x")
                os.utime(p, (now - 1000 + i, now - 1000 + i))
            prune_logs(d)
            self.assertEqual(sorted(os.listdir(d)), [f"f{i:02}.log" for i in range(2, 16)])

    def test_prune_trims_big_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "big.log")
            with open(p, "wb") as f:
                f.write(b"a" * 500_000 + b"b" * 1_000_000)
            prune_logs(d)
            data = open(p, "rb").read()
            self.assertEqual(len(data), 1_000_000)
            self.assertEqual(set(data), {ord("b")})


if __name__ == "__main__":
    unittest.main()
