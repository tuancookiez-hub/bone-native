"""python tools/crashes_test.py: the receiver and the list of `bone crashes`, on this computer alone."""
import contextlib, http.client, http.server, io, json, pathlib, plistlib, struct, sys, tempfile, threading, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import crashes, privacy

STOP = {"form": 1, "id": "com.example.shop", "kind": "stop", "name": "bounds_check", "text": "trap: bounds_check in app:app.on at app.blood:4: index 9 out of bounds for len 2", "time": 1767000000000,
        "app": "1.2 (34)", "bone": "0.2.0", "system": "Android 16", "phone": "Example One", "language": "de-CH", "last": ["Add", "Tick*12"]}


class Crashes(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = pathlib.Path(folder.name)

    def server(self, limit=None, **more):
        shelf = crashes.Shelf(self.at / "box", **more)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), crashes.door(shelf, limit or crashes.Limit(), False))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.port = server.server_port
        return shelf

    def ask(self, method, body=None, **headers):
        line = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        line.request(method, "/", body, headers)
        answer = line.getresponse()
        out = answer.status, answer.read()
        line.close()
        return out

    def test_a_report_comes_in_and_only_the_secret_reads_it(self):
        shelf = self.server()
        self.assertEqual(self.ask("POST", json.dumps(STOP))[0], 204)
        self.assertEqual(self.ask("POST", json.dumps(STOP))[0], 204)
        self.assertEqual(self.ask("GET")[0], 404)
        self.assertEqual(self.ask("GET", Authorization="Bearer nonsense")[0], 404)
        reports = crashes.fetch(f"http://127.0.0.1:{self.port}/", shelf.secret)
        self.assertEqual([r["last"] for r in reports], [["Add", "Tick*12"]])

    def test_what_is_no_report_stays_out(self):
        shelf = self.server(most=1)
        for body, code in ((b"{", 400), (b"[]", 400), (b"[" * 20000, 400), (b'{"form":1,"kind":"other"}', 400), (b"x" * 40000, 413)):
            self.assertEqual(self.ask("POST", body)[0], code)
        self.assertEqual(self.ask("POST", json.dumps({**STOP, "text": "a\x1b[2Jb", "person": "Ada", "time": "x"}))[0], 204)
        self.assertEqual(self.ask("POST", json.dumps(STOP))[0], 503)
        one, = shelf.all()
        self.assertEqual((one["text"], one["time"], "person" in one), ("a[2Jb", 0, False))

    def test_nobody_floods_it(self):
        self.server(limit=crashes.Limit(each=2))
        self.assertEqual([self.ask("POST", json.dumps({**STOP, "time": n}))[0] for n in range(3)], [204, 204, 429])
        limit = crashes.Limit(each=1, all_=2)
        self.assertEqual([limit.takes(who, 0.1) for who in "aabc"], [True, False, True, False])
        self.assertTrue(limit.takes("a", 3601))

    def test_the_same_fault_is_one_line(self):
        moved = {**STOP, "text": STOP["text"].replace(":4:", ":61:").replace("index 9", "index 3"), "app": "1.3 (35)", "phone": "Example Two", "time": STOP["time"] + 86400000}
        signal = {**STOP, "kind": "signal", "name": "SIGSEGV", "text": "app+0x1a\n"}
        found = crashes.groups([STOP, signal, moved])
        self.assertEqual([len(g) for g in found], [2, 1])
        line = crashes.table(found).splitlines()[1]
        self.assertEqual(line.split()[:4], ["1", "2", "2", "2"])
        self.assertIn("bounds_check in app.on, app.blood:61", line)

    def test_one_of_them_with_its_code(self):
        (self.at / "Info.plist").write_bytes(plistlib.dumps({"CFBundleShortVersionString": "1.2", "CFBundleVersion": "34", "CFBundleExecutable": "NoSuchApp"}))
        (self.at / "app.blood").write_text("one\ntwo\nthree\nlet x = list[9]\nfive\n", "utf-8")
        said = crashes.show([STOP], self.at)
        self.assertIn(">    4  let x = list[9]", said)
        self.assertIn("Add, Tick*12", said)
        self.assertNotIn("may have moved", said)

    def test_names_of_functions(self):
        # The smallest Mach-O with a list of names: a segment that begins at 0x1000, and two functions.
        names = b"\0_app.on\0_app.draw\0"
        head = struct.pack("<IIIIIIII", 0xFEEDFACF, 0, 0, 0, 2, 0, 0, 0)
        text = struct.pack("<II16sQ", 0x19, 32, b"__TEXT", 0x1000)
        at = len(head) + len(text) + 24
        table = struct.pack("<IIIIII", 2, 24, at, 2, at + 32, len(names))
        list_ = struct.pack("<IBBHQ", 1, 0x0F, 1, 0, 0x1010) + struct.pack("<IBBHQ", 9, 0x0F, 1, 0, 0x1100)
        found = crashes.symbols(head + text + table + list_ + names)
        self.assertEqual(found, [(0x10, "_app.on"), (0x100, "_app.draw")])
        self.assertEqual(crashes.named("app+0x24", found), "app+0x24  _app.on")

    def test_the_command_reads_a_folder(self):
        crashes.Shelf(self.at / "box").put(crashes.clean(STOP))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            crashes.main(["show", "1", "--folder", str(self.at / "box")], None)
        self.assertIn("Example One", out.getvalue())
        with self.assertRaises(SystemExit):
            crashes.fetch("http://example.com/", "x" * 20)

    def test_the_stores_hear_of_it(self):
        (self.at / "Info.plist").write_bytes(plistlib.dumps({"BoneCrashURL": "https://a.example.com/"}))
        self.assertEqual(privacy.said(self.at)[0].data, {"CrashData": (["AppFunctionality"], False, False)})
        self.assertIn("Crash logs", privacy.answers(self.at))
        (self.at / "Info.plist").write_bytes(plistlib.dumps({}))
        self.assertEqual(privacy.said(self.at)[0].data, {})


if __name__ == "__main__":
    unittest.main()
