import http.client, json, os, tempfile, threading, unittest
from jobpipe.server import make_server


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        web = os.path.join(self.dir.name, "web")
        os.makedirs(web)
        with open(os.path.join(web, "index.html"), "w") as f:
            f.write("<title>Job search board</title>")
        self.srv = make_server(0, os.path.join(self.dir.name, "b.sqlite"), web,
                               profile=lambda: {"versions": [{"key": "general", "title": "QA", "file": "A_QA.pdf"}]})
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.dir.cleanup()

    def req(self, method, path, body=None, headers=None, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = {"Host": host or f"localhost:{self.port}"}
        h.update(headers or {})
        c.request(method, path, body=body, headers=h)
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, data

    def put(self, id_, obj, headers=None):
        return self.req("PUT", f"/api/apps/{id_}", json.dumps(obj),
                        {"X-Jobboard": "1", "Content-Type": "application/json", **(headers or {})})

    def test_binds_localhost_only(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_get_index(self):
        s, b = self.req("GET", "/")
        self.assertEqual(s, 200)
        self.assertIn(b"Job search board", b)

    def test_put_then_list(self):
        self.assertEqual(self.put("a1", {"company": "X"})[0], 200)
        s, b = self.req("GET", "/api/apps")
        self.assertEqual(json.loads(b)["apps"], [{"company": "X", "id": "a1"}])

    def test_delete_missing_404(self):
        self.assertEqual(self.req("DELETE", "/api/apps/zz", headers={"X-Jobboard": "1"})[0], 404)

    def test_bad_id_400(self):
        self.assertEqual(self.put("..%2Fx", {"a": 1})[0], 400)

    def test_non_object_400(self):
        s, _ = self.req("PUT", "/api/apps/a1", "[1,2]", {"X-Jobboard": "1"})
        self.assertEqual(s, 400)

    def test_body_too_large_413(self):
        # Send only the headers: the server refuses by Content-Length without reading the body.
        # Streaming a real oversized body races the server closing the socket (reset on CI runners).
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.putrequest("PUT", "/api/apps/a1", skip_host=True)
        c.putheader("Host", f"localhost:{self.port}")
        c.putheader("X-Jobboard", "1")
        c.putheader("Content-Length", "262145")
        c.endheaders()
        r = c.getresponse()
        r.read()
        c.close()
        self.assertEqual(r.status, 413)

    def test_bad_host_403(self):
        self.assertEqual(self.req("GET", "/api/apps", host="evil.example")[0], 403)

    def test_write_without_header_403(self):
        s, _ = self.req("PUT", "/api/apps/a1", json.dumps({"a": 1}))
        self.assertEqual(s, 403)


class ServerExtrasTest(ServerTest):
    def test_profile_endpoint(self):
        st, data = self.req("GET", "/api/profile")
        self.assertEqual((st, json.loads(data)["versions"][0]["key"]), (200, "general"))

    def test_query_string_ignored(self):
        self.assertEqual(self.req("GET", "/api/apps?x=1")[0], 200)

    def test_bad_content_length_400(self):
        for bad in ("abc", "-5"):
            st, _ = self.req("PUT", "/api/apps/a1", "{}", {"X-Jobboard": "1", "Content-Length": bad})
            self.assertEqual(st, 400, bad)


if __name__ == "__main__":
    unittest.main()
