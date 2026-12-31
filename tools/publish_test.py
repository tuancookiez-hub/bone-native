"""python tools/publish_test.py: what `bone publish` says, and what it sends, to a small stand-in for Google on this computer. Nothing is built and nobody else is asked."""
import base64, contextlib, hashlib, http.server, io, json, os, pathlib, plistlib, random, tempfile, threading, unittest, urllib.parse
from unittest import mock

import pictures, png, publish, to_google
from addons import Wrong

GOOD = {"CFBundleName": "Shopping", "CFBundleExecutable": "Shopping", "CFBundleIdentifier": "com.somebody.shopping", "CFBundleShortVersionString": "1.2", "CFBundleVersion": "7"}


def prime(bits, dice):
    while True:
        n = dice.getrandbits(bits) | 3 << bits - 2 | 1
        if n % 65537 != 1 and all(n % p for p in (3, 5, 7, 11, 13, 17, 19, 23)) and all(pow(a, n - 1, n) == 1 for a in (2, 3, 5)):
            return n


def der(kind, data):
    size = len(data)
    long = size.to_bytes((size.bit_length() + 7) // 8, "big")
    return bytes([kind]) + (bytes([size]) if size < 128 else bytes([0x80 | len(long)]) + long) + data


def key():
    """A key for nothing, made anew each time, so that none lies in the repository."""
    dice = random.Random(7)
    p, q = prime(1024, dice), prime(1024, dice)
    n, e = p * q, 65537
    d = pow(e, -1, (p - 1) * (q - 1))
    whole = b"".join(der(2, x.to_bytes(x.bit_length() // 8 + 1, "big")) for x in (0, n, e, d, p, q, d % (p - 1), d % (q - 1), pow(q, -1, p)))
    outer = der(0x30, der(2, b"\0") + der(0x30, bytes.fromhex("06092a864886f70d0101010500")) + der(4, der(0x30, whole)))
    text = base64.encodebytes(outer).decode()
    return n, e, f"-----BEGIN PRIVATE KEY-----\n{text}-----END PRIVATE KEY-----\n"


class Play(http.server.BaseHTTPRequestHandler):
    """As much of Google Play as is asked. `rule` says how the app is there: plain, draft (never released) or watched (Google reviews each change itself)."""
    rule, seen, n, e, bundle = "plain", [], 0, 0, b""

    def say(self, code, table=None):
        data = json.dumps(table).encode() if table is not None else b""
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def no(self, text):
        self.say(400, {"error": {"code": 400, "message": text}})

    def do(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        cls, path, query = type(self), *(self.path.split("?", 1) + [""])[:2]
        cls.seen.append(f"{self.command} {self.path}")
        if path == "/token":
            head, words, sign = urllib.parse.parse_qs(body.decode())["assertion"][0].split(".")
            block = pow(int.from_bytes(base64.urlsafe_b64decode(sign + "=="), "big"), cls.e, cls.n).to_bytes(256, "big")
            right = block.endswith(to_google.SHA256 + hashlib.sha256(f"{head}.{words}".encode()).digest()) and block.startswith(b"\0\1\xff")
            return self.say(200, {"access_token": "pass", "expires_in": 3599}) if right else self.say(400, {"error": "invalid_grant", "error_description": "Invalid JWT Signature."})
        if self.headers.get("Authorization") != "Bearer pass":
            return self.say(401, {"error": {"code": 401, "message": "no pass"}})
        edits = "/androidpublisher/v3/applications/com.somebody.shopping/edits"
        if self.command == "POST" and path == edits:
            return self.say(200, {"id": "42"})
        more = path.removeprefix("/upload").removeprefix(edits + "/42")
        if more == "/bundles" and self.command == "POST":
            cls.bundle = body
            return self.say(200, {"versionCode": 7, "sha256": hashlib.sha256(body).hexdigest()})
        if more == "/bundles":
            return self.say(200, {"bundles": [{"versionCode": 5}]})
        if more == "/apks":
            return self.say(200, {})
        if more == "/tracks":
            return self.say(200, {"tracks": [{"track": "production"}, {"track": "internal"}]})
        if more.startswith("/tracks/"):
            cls.release = more, json.loads(body)
            return self.say(200, {})
        if more == ":commit":
            if cls.rule == "watched" and "changesNotSentForReview" in query:
                return self.no("Changes are sent for review automatically. The query parameter changesNotSentForReview must not be set.")
            if cls.rule == "draft" and cls.release[1]["releases"][0]["status"] != "draft":
                return self.no("Only releases with status draft may be created on draft app.")
            return self.say(200, {"id": "42"})
        if self.command == "DELETE":
            return self.say(204)
        self.say(404, {"error": {"code": 404, "message": "not here"}})
    do_GET = do_POST = do_PUT = do_DELETE = do

    def log_message(self, *_):
        pass


class Publish(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = pathlib.Path(folder.name) / "shopping"
        self.app.mkdir()
        (self.app / "package.blood").write_text('Package { name: "app" }\n', "utf-8")
        self.info()
        self.icon(b"\xff")

    def info(self, **more):
        self.table = {k: v for k, v in {**GOOD, **more}.items() if v is not None}
        (self.app / "Info.plist").write_bytes(plistlib.dumps(self.table))

    def icon(self, solid, side=1024):
        png.write(png.Png(side, side, [bytearray(b"\x20\x40\x60" + solid) * side] * side), self.app / "icon.png")

    def stops(self):
        return {f["about"] for f in publish.look(self.app, quick=True) if f["level"] == publish.STOP}

    def test_a_good_app(self):
        self.assertEqual(self.stops(), set())

    def test_icon(self):
        self.icon(b"\x00")
        self.assertEqual(self.stops(), {"icon"})
        self.icon(b"\xff", 512)
        self.assertEqual(self.stops(), {"icon"})
        (self.app / "icon.png").unlink()
        self.assertEqual(self.stops(), {"icon"})

    def test_card_of_the_app(self):
        self.info(CFBundleIdentifier="com.example.shopping", CFBundleShortVersionString="1.2 beta", CFBundleVersion="1.2.3.4", CFBundleName="A" * 31)
        self.assertEqual(self.stops(), {"id", "version", "build number", "name"})

    def test_a_number_that_was_sent(self):
        publish.remember(self.app, "android", "1.1", 7)
        self.assertEqual(self.stops(), {"build number"})
        self.info(CFBundleVersion="1.0.1")
        self.assertEqual(self.stops(), set())
        publish.remember(self.app, "ios", "1.10", 202701010000)
        self.assertEqual(self.stops(), {"version"})

    def test_leftovers(self):
        code = self.app / "app.blood"
        code.write_text('// http://192.168.1.4 was here\nlet a = "https://api.somebody.com"\n', "utf-8")
        self.assertEqual(self.stops(), set())
        for host in ("192.168.1.4:8080", "localhost:3000", "10.0.2.2", "172.20.0.1", "mac.local"):
            code.write_text(f'let a = "http://{host}/list"\n', "utf-8")
            self.assertEqual(self.stops(), {"leftovers"}, host)
        code.unlink()
        (self.app / "mine.p8").write_text("x")
        self.assertEqual(self.stops(), {"leftovers"})

    def test_privacy_and_words(self):
        self.info(BoneCollects={"Shoes": {"for": ["Analytics"], "linked": True}})
        (self.app / "words").mkdir()
        (self.app / "words/en.txt").write_text("title = List\n", "utf-8")
        (self.app / "words/de.txt").write_text("titel = Liste\n", "utf-8")
        self.assertEqual(self.stops(), {"privacy file", "languages"})


class Google(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Play.n, Play.e, cls.pem = key()
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Play)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = pathlib.Path(folder.name)
        Play.seen, Play.bundle, Play.rule = [], b"", "plain"
        self.file = self.at / "account.json"
        self.file.write_text(json.dumps({"type": "service_account", "client_email": "robot@somebody.example", "private_key": self.pem, "private_key_id": "1"}), "utf-8")

    def send(self, rule="plain", version="7", **more):
        """All of `bone publish android` behind its checks, with a bundle that is none."""
        Play.rule = rule
        app, bundle = self.at / "shopping", self.at / "Shopping.aab"
        app.mkdir(exist_ok=True)

        def build(words, **_):
            bundle.write_bytes(b"bundle" * 1000)
            return mock.Mock(returncode=0)
        google = lambda table, package: to_google.Google(table, package, self.url, self.url + "/token")
        with mock.patch.object(publish, "made_file", lambda *_: bundle), mock.patch.object(publish.subprocess, "run", build), \
                mock.patch.dict(os.environ, {"BONE_PLAY_KEY": str(self.file)}), contextlib.redirect_stdout(io.StringIO()) as said:
            publish.android(app, {**GOOD, "CFBundleVersion": version}, True, more.get("may_review", False), google)
        return said.getvalue(), publish.sent(app)

    def test_sent_to_the_internal_test_only(self):
        said, kept = self.send()
        self.assertEqual(Play.bundle, b"bundle" * 1000)
        self.assertEqual(Play.release, ("/tracks/internal", {"track": "internal", "releases": [{"name": "1.2 (7)", "versionCodes": ["7"], "status": "completed"}]}))
        commits = [line for line in Play.seen if ":commit" in line]
        self.assertEqual(len(commits), 1)
        self.assertIn("changesNotSentForReview=true", commits[0])
        self.assertIn("ERROR_IF_IN_REVIEW", commits[0])
        self.assertFalse([line for line in Play.seen if "production" in line])
        self.assertEqual(kept["android"]["number"], 7)
        self.assertNotIn("PRIVATE KEY", said)

    def test_an_app_that_was_never_released(self):
        said, _ = self.send("draft")
        self.assertEqual(Play.release[1]["releases"][0]["status"], "draft")
        self.assertIn("as a draft", said)

    def test_review_only_after_a_word(self):
        with self.assertRaisesRegex(Wrong, "nothing was sent"):
            self.send("watched")
        self.assertTrue(Play.seen[-1].startswith("DELETE"))
        self.assertEqual(publish.sent(self.at / "shopping"), {})
        self.send("watched", may_review=True)

    def test_a_number_that_google_has(self):
        with self.assertRaisesRegex(Wrong, "has a build 5"):
            self.send(version="5")
        self.assertEqual(Play.bundle, b"")

    def test_files_that_are_no_account(self):
        self.file.write_text('{"type": "authorized_user"}', "utf-8")
        with self.assertRaisesRegex(Wrong, "no key of a service account"):
            to_google.account(self.file)
        with self.assertRaisesRegex(Wrong, "cannot be read"):
            to_google.numbers("-----BEGIN PRIVATE KEY-----\nAAAA\n-----END PRIVATE KEY-----")


class Pictures(unittest.TestCase):
    def test_the_file(self):
        plan = pictures.Plan('look both\npaper #102030\npicture a\nsay en Hello you\nsay pt-BR Oi\ntap "page/new"\ntype "page/field" "two words"\npicture b\nscroll "page" 300\n')
        self.assertEqual((plan.look, plan.colors["paper"]), ("both", "#102030"))
        self.assertEqual(plan.pictures[0], {"name": "a", "say": {"en": "Hello you", "pt-br": "Oi"}, "steps": [["tap", "page/new"], ["type", "page/field", "two words"]]})
        self.assertEqual(plan.pictures[1]["steps"], [["scroll", "page", 300.0]])
        self.assertEqual(len(pictures.Plan().pictures), 1)
        for wrong in ("say en Hello", "picture a\ntap", "picture a\npicture a", "picture a\nscroll \"x\" far", "look grey"):
            with self.assertRaises(Wrong, msg=wrong):
                pictures.Plan(wrong)

    def test_sizes_are_those_of_the_phones(self):
        import fits
        known = {p["id"] for p in fits.phones()}
        for name, _, phone, own, (wide, high) in pictures.SHOTS:
            if own:
                self.assertEqual((own[0] * own[2], own[1] * own[2]), (wide, high), name)
            else:
                self.assertIn(phone, known)


if __name__ == "__main__":
    unittest.main()
