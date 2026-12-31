"""Tests of tools/ota.py: python tools/ota_test.py. The keys are made for them and thrown away."""
import contextlib, io, pathlib, plistlib, sys, tempfile, unittest, urllib.request, threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bone, ota


class Updates(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = pathlib.Path(folder.name).resolve()
        self.app, self.keys, self.out = self.at / "app", self.at / "keys", self.at / "out"
        self.app.mkdir()
        (self.app / "package.blood").write_text("")
        (self.app / "look.blood").write_text("old")
        self.info(BoneUpdateURL="https://a.test/u")
        said = self.say("keys")
        self.assertIn("Your keys are in", said)
        self.public = ota.public_of(self.keys / "private.pem")
        self.info(BoneUpdateURL="https://a.test/u", BoneUpdateKey=self.public)
        # No compiler here: the module is made of what the app says.
        self.fits, real = "f1", ota.make_module

        def made(app, out, more=None):
            with tempfile.TemporaryDirectory() as t:
                app = ota.laid_over(app, more, t) if more else app
                out.write_bytes(b"\0asm" + (app / "look.blood").read_bytes())
            return self.fits
        ota.make_module = made
        self.addCleanup(setattr, ota, "make_module", real)

    def info(self, **more):
        (self.app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "com.me.app", **more}))

    def say(self, what, *words):
        """Runs the command and gives what it said, also when it refused."""
        out = io.StringIO()
        more = () if what == "build" else ("--keys", str(self.keys))
        with contextlib.redirect_stdout(out):
            try:
                ota.main([what, *map(str, words), str(self.app), *more], bone.take_app)
            except SystemExit as e:
                return f"no: {e}"
        return out.getvalue()

    def now(self):
        return ota.facts((self.out / "update.txt").read_bytes())

    def test_keys_stay(self):
        before = (self.keys / "private.pem").read_bytes()
        said = self.say("keys")
        self.assertIn("They stay as they are", said)
        self.assertIn(self.public, said)
        self.assertNotIn("PRIVATE", said)
        self.assertEqual((self.keys / "private.pem").read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.keys.iterdir()), [".gitignore", "private.pem"])

    def test_no_keys_in_a_project(self):
        (self.at / "repo/.git").mkdir(parents=True)
        for place in (self.app / "keys", self.at / "repo/deep/keys", ota.ROOT / "keys"):
            with self.assertRaises(SystemExit):
                ota.key_folder(self.app, str(place))
            self.assertFalse(place.exists())

    def test_the_note_is_what_the_app_reads(self):
        self.assertIn("Update 1 of com.me.app", self.say("publish", self.out, "--note", "Larger buttons"))
        whole = (self.out / "update.txt").read_bytes()
        self.assertRegex(whole.decode(), r"\Abone update 1\nnumber 1\napp com\.me\.app\nfits f1\nfile update-1\.wasm\nsize 7\nsha256 [0-9a-f]{64}\nnote Larger buttons\nsign [A-Za-z0-9+/=]+\n\Z")
        self.assertTrue(ota.is_from(whole, self.public))
        self.assertFalse(ota.is_from(whole.replace(b"number 1", b"number 2"), self.public))
        self.assertEqual(sorted(p.name for p in self.out.iterdir()), ["update-1.txt", "update-1.wasm", "update.txt"])

    def test_numbers_only_grow(self):
        for n in (1, 2, 3):
            self.say("publish", self.out)
            self.assertEqual(self.now()["number"], str(n))
        self.assertIn("The next number is 4", self.say("publish", self.out, "--number", 3))
        self.say("publish", self.out, "--number", 9)
        self.assertEqual(self.now()["number"], "9")
        # The store's version has everything up to 20 in it.
        self.info(BoneUpdateURL="https://a.test/u", BoneUpdateKey=self.public, BoneUpdateNumber=20)
        self.say("publish", self.out)
        self.assertEqual(self.now()["number"], "21")

    def test_back(self):
        self.assertIn("no: Nothing was published", self.say("publish", self.out, "--store"))
        self.say("publish", self.out)
        (self.app / "look.blood").write_text("new!")
        self.say("publish", self.out)
        self.say("publish", self.out, "--again", 1)
        self.assertEqual((self.now()["number"], self.now()["file"], self.now()["size"]), ("3", "update-1.wasm", "7"))
        self.say("publish", self.out, "--store")
        self.assertEqual((self.now()["number"], self.now()["file"], self.now()["size"], self.now()["sha256"]), ("4", "none", "0", "none"))
        self.assertTrue(ota.is_from((self.out / "update.txt").read_bytes(), self.public))
        self.assertIn("no: Update 4 was the way back", self.say("publish", self.out, "--again", 4))
        self.assertIn("no: ", self.say("publish", self.out, "--again", 8))
        (self.out / "update-2.wasm").write_bytes(b"\0asmevil")
        self.assertIn("missing or has changed", self.say("publish", self.out, "--again", 2))
        self.assertEqual(self.now()["number"], "4")

    def test_other_files_for_one_update(self):
        (self.app / "look-1.txt").write_text("other")
        self.assertIn("no such files", self.say("publish", self.out, "--with", "look.blood=look-2.txt"))
        self.say("publish", self.out, "--with", "look.blood=look-1.txt")
        self.assertEqual((self.out / "update-1.wasm").read_bytes(), b"\0asmother")
        self.assertEqual((self.app / "look.blood").read_text(), "old")

    def test_what_is_refused(self):
        self.say("publish", self.out)
        before = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.info(BoneUpdateKey="AAAA")
        self.assertIn("belongs to another key", self.say("publish", self.out))
        self.info(BoneUpdateKey=self.public)
        self.assertIn("one line", self.say("publish", self.out, "--note", "a\nsign x"))
        self.assertIn("too long", self.say("publish", self.out, "--note", "a" * 5000))
        self.assertIn("do not go together", self.say("publish", self.out, "--store", "--again", 1))
        (self.app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "com.me.other", "BoneUpdateKey": self.public}))
        self.assertIn("a folder of its own", self.say("publish", self.out))
        self.assertEqual({p.name: p.read_bytes() for p in self.out.iterdir()}, before)

    def test_another_native_part_is_told(self):
        self.say("publish", self.out)
        self.fits = "f2"
        self.assertIn("native part is another one", self.say("publish", self.out))

    def test_serve(self):
        self.say("publish", self.out)
        s = ota.server(self.out, 0)
        self.addCleanup(s.server_close)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.shutdown)
        with contextlib.redirect_stdout(io.StringIO()), urllib.request.urlopen(f"http://127.0.0.1:{s.server_address[1]}/update.txt") as r:
            self.assertEqual(r.read(), (self.out / "update.txt").read_bytes())
            self.assertEqual(r.headers["Cache-Control"], "no-store")


if __name__ == "__main__":
    unittest.main()
