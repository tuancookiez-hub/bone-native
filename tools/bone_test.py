"""Tests of tools/bone.py and tools/doctor.py: python tools/bone_test.py"""
import contextlib, io, os, pathlib, plistlib, subprocess, sys, tempfile, unittest
import xml.etree.ElementTree as xml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import addons, bone, doctor, live, replay

ANDROID = "{http://schemas.android.com/apk/res/android}"


@contextlib.contextmanager
def inside(folder):
    """contextlib.chdir, which Apple's Python does not have."""
    before = os.getcwd()
    os.chdir(folder)
    try:
        yield
    finally:
        os.chdir(before)


class Bone(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = pathlib.Path(folder.name).resolve()

    def app(self, name):
        (self.at / name).mkdir()
        for file in ("package.blood", "Info.plist"):
            (self.at / name / file).write_text("")
        return self.at / name

    def test_which_app(self):
        mine, other = self.app("mine"), self.app("other")
        (mine / "deep").mkdir()
        with inside(mine / "deep"):
            words = ["-k", "a tap"]
            self.assertEqual(bone.take_app(words), mine)
            self.assertEqual(words, ["-k", "a tap"])
            words = ["../../other", "-k"]
            self.assertEqual(bone.take_app(words), other)
            self.assertEqual(words, ["-k"])
            words = ["--no-open", "../../other"]
            self.assertEqual(bone.take_app(words), other)
            self.assertEqual(words, ["--no-open"])
            words = ["-k", "../../other"]
            self.assertEqual(bone.take_app(words), mine)
            self.assertEqual(words, ["-k", "../../other"])
            with self.assertRaises(SystemExit):
                bone.take_app(["../nothing"])
        with inside(self.at), self.assertRaises(SystemExit):
            bone.take_app([])

    def test_framework_stays_as_it_was(self):
        root, bone.ROOT = bone.ROOT, self.at
        self.addCleanup(setattr, bone, "ROOT", root)
        file = self.at / "package.lock"
        file.write_bytes(b"old")

        def work():
            file.write_bytes(b"new")
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            bone.kept(work)
        self.assertEqual(file.read_bytes(), b"old")

    def test_add_on_with_changes_stays(self):
        app = self.app("mine")
        (app / "Info.plist").write_bytes(plistlib.dumps({}))
        there, file = app / "addons/lamp", app / "addons/lamp/lamp.blood"

        def say(what, *words):
            with contextlib.redirect_stdout(io.StringIO()):
                return what([*words, "--yes"], lambda _: app)
        with contextlib.redirect_stdout(io.StringIO()):
            addons.new([str(self.at / "lamp")])
        add = lambda: say(addons.add, str(self.at / "lamp"))
        self.assertEqual(add(), 0)
        self.assertEqual(add(), 0)
        old = file.read_bytes()
        file.write_bytes(old + b"// mine\n")
        with self.assertRaisesRegex(addons.Wrong, "changes that are only there"):
            add()
        self.assertTrue(file.read_bytes().endswith(b"// mine\n"))
        file.write_bytes(old)
        (there / ".git").mkdir()
        for what, name in ((addons.add, str(self.at / "lamp")), (addons.remove, "lamp")):
            with self.assertRaisesRegex(addons.Wrong, "has a .git"):
                say(what, name)
        self.assertTrue((there / ".git").is_dir())
        (there / ".git").rmdir()
        self.assertEqual(say(addons.remove, "lamp"), 0)
        self.assertFalse(there.exists())
        self.assertEqual(add(), 0)

    def test_newest(self):
        self.assertIsNone(doctor.newest(self.at / "none"))
        for name in ("9.0.0", "28.2.13676358", "28.0.1", "notes"):
            (self.at / name).mkdir()
        self.assertEqual(doctor.newest(self.at).name, "28.2.13676358")
        (self.at / "platforms").mkdir()
        for name in ("android-9", "android-36", "android-36-ext19", "android-36.1", "android-Baklava"):
            (self.at / "platforms" / name).mkdir()
        self.assertEqual(doctor.newest(self.at / "platforms").name, "android-36.1")

    def features(self, *words):
        return subprocess.run([sys.executable, str(doctor.ROOT / "tools/features.py"), *map(str, words)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, universal_newlines=True)

    def test_names_in_the_manifest(self):
        plist, to = self.at / "Info.plist", self.at / "AndroidManifest.xml"
        for name, label in (("Tom & Jerry", "Tom & Jerry"), ("A/B", "A/B"), ('x <y> "z"', 'x <y> "z"'), ("Caf\u00e9 \u65e5\u672c", "Caf\u00e9 \u65e5\u672c"), ("@home", "\\@home"), ("{id}", "{id}"), ("a\\1", "a\\\\1")):
            plist.write_bytes(plistlib.dumps({"CFBundleName": "Other", "CFBundleDisplayName": name, "CFBundleIdentifier": "com.me.app", "BoneDomain": "a.example&b", "CFBundleURLTypes": [{"CFBundleURLSchemes": ['me"&']}]}))
            done = self.features("begin", plist, to, "1002003", "1.2.3")
            self.assertEqual(done.returncode, 0, done.stderr)
            done = self.features("android", plist, to, self.at / "res")
            self.assertEqual(done.returncode, 0, done.stderr)
            root = xml.fromstring(to.read_bytes())
            self.assertEqual((root.get("package"), root.get(ANDROID + "versionCode"), root.get(ANDROID + "versionName")), ("com.me.app", "1002003", "1.2.3"))
            self.assertEqual(root.find("application").get(ANDROID + "label"), label)
            self.assertIn("com.me.app.share", [p.get(ANDROID + "authorities") for p in root.iter("provider")])
            links = [(d.get(ANDROID + "scheme"), d.get(ANDROID + "host")) for d in root.iter("data")]
            self.assertEqual(links, [('me"&', None), ("https", "a.example&b")])

    def test_id_that_android_does_not_take(self):
        plist = self.at / "Info.plist"
        plist.write_bytes(plistlib.dumps({"CFBundleName": "Other", "CFBundleIdentifier": 'com.me-too.app"'}))
        self.assertIn("Android wants", self.features("begin", plist, self.at / "x.xml", "1", "1").stderr)

    def test_numbers_of_a_recording(self):
        self.assertEqual(replay.step("wait 30", 1), ["t.wait(30.0)"])
        self.assertEqual(replay.step('scroll "page" 1.5e-05', 1), ['t.scroll_to("page", 1.5e-05)'])
        with self.assertRaises(SystemExit):
            replay.step("wait 1.0);other(2.0", 1)

    def test_what_was_saved(self):
        file, more = self.at / "app.blood", self.at / "app_tests.blood"
        file.write_bytes(b"one")
        watch = live.Watch(self.at)
        self.assertIsNone(watch.saved())
        self.assertEqual(watch.saved(asked=True), (set(), False))
        file.write_bytes(b"one // said")
        self.assertEqual(watch.saved(), ({"app.blood"}, False))
        more.write_bytes(b"a test")
        self.assertEqual(watch.saved(), ({"app_tests.blood"}, False))
        file.write_bytes(b"three")
        self.assertEqual(watch.saved(), ({"app.blood"}, True))
        self.assertIsNone(watch.saved())
        file.unlink()
        self.assertEqual(watch.saved(), ({"app.blood"}, True))

    def test_file_that_is_gone(self):
        self.assertIsNone(live.sense(self.at / "gone.blood"))


if __name__ == "__main__":
    unittest.main()
