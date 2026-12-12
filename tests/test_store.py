import json, os, tempfile, unittest
from jobpipe.store import connect, list_apps, get_app, put_app, delete_app, get_meta, set_meta


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "b.sqlite")
        self.conn = connect(self.path)

    def tearDown(self):
        self.conn.close()
        self.dir.cleanup()

    def test_put_list_roundtrip(self):
        put_app(self.conn, "a1", {"company": "Northwind Labs"})
        self.assertEqual(list_apps(self.conn), [{"company": "Northwind Labs", "id": "a1"}])

    def test_put_replaces_whole_record(self):
        put_app(self.conn, "a1", {"a": 1, "b": 2})
        put_app(self.conn, "a1", {"a": 3})
        self.assertEqual(get_app(self.conn, "a1"), {"a": 3, "id": "a1"})

    def test_delete_returns_false_when_missing(self):
        self.assertFalse(delete_app(self.conn, "nope"))
        put_app(self.conn, "a1", {})
        self.assertTrue(delete_app(self.conn, "a1"))

    def test_meta_roundtrip(self):
        self.assertIsNone(get_meta(self.conn, "k"))
        set_meta(self.conn, "k", "v")
        self.assertEqual(get_meta(self.conn, "k"), "v")

    def test_two_connections_write_without_lock_error(self):
        other = connect(self.path)
        try:
            for i in range(50):
                put_app(self.conn, f"x{i}", {"i": i})
                put_app(other, f"y{i}", {"i": i})
        finally:
            other.close()
        self.assertEqual(len(list_apps(self.conn)), 100)

if __name__ == "__main__":
    unittest.main()
