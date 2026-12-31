"""python tools/move_test.py: how `bone move` keeps versions and points an app at them, without the internet and without building."""
import contextlib, hashlib, io, pathlib, plistlib, tempfile, unittest, zipfile
from unittest import mock

import doctor, move
from addons import Wrong


def pack(version, evil=None):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        top = f"bone-native-{version}/"
        z.writestr(top + "tools/doctor.py", f'BLOOD = "{doctor.BLOOD}"\nVERSION = "{version}"\n')
        z.writestr(top + "tools/bone.py", 'if what == "check": pass\n')
        z.writestr(top + "bone/view.blood", "namespace bone\n")
        if evil:
            z.writestr(evil, "x")
    return out.getvalue()


class Move(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = pathlib.Path(folder.name).resolve()
        self.old = self.at / "bone-native-0.0.1"
        move.unpack(pack("0.0.1"), self.old)
        self.app = self.at / "app"
        self.app.mkdir()
        (self.app / "package.blood").write_bytes(b'Package {\r\n    deps: [Dep { name: "bone", source: .Path { path: "../bone-native-0.0.1/bone" }, allow_ffi: true }, Dep { name: "mine", source: .Path { path: "../mine" } }]\r\n}\r\n')
        (self.app / "Info.plist").write_bytes(plistlib.dumps({"BoneShop": True}))
        (self.app / "AGENTS.md").write_text("Look in `../bone-native-0.0.1/docs` and in `..`.\n", "utf-8")
        self.before = self.all()
        self.data = {v: pack(v) for v in ("0.0.1", "0.0.2")}
        self.asked = []

    def all(self):
        return {f.name: f.read_bytes() for f in self.app.iterdir()}

    def ask(self, url, most=0):
        self.asked.append(url)
        if url == move.RELEASES:
            import json
            return json.dumps([{"tag_name": "v" + v, "draft": False, "prerelease": False, "published_at": "2026-12-01T", "html_url": "x", "body": "", "assets": [
                {"name": f"bone-native-{v}.zip", "browser_download_url": v, "digest": "sha256:" + self.sum(v)}]} for v in self.data]).encode()
        return self.data[url]

    def sum(self, v):
        return hashlib.sha256(self.data[v]).hexdigest()

    def go(self, *words, well=True):
        with mock.patch.object(move, "ask", self.ask), mock.patch.object(move, "tried", lambda *_: well), mock.patch.object(doctor, "blood", lambda: ["blood"]), \
                mock.patch.object(doctor, "hear", lambda *_: "blood " + doctor.BLOOD), contextlib.redirect_stdout(io.StringIO()) as said:
            return move.main([*words, "--into", str(self.at)], lambda _: self.app), said.getvalue()

    def test_there_and_back(self):
        self.assertEqual(self.go("0.0.2")[0], 0)
        self.assertEqual(move.read(self.app), ("0.0.2", [("0.0.1", "../bone-native-0.0.1")]))
        self.assertEqual(move.version_of(move.place(self.app)), "0.0.2")
        package = self.all()["package.blood"]
        self.assertIn(b'"../mine"', package)
        self.assertIn(b"\r\n", package)
        self.assertEqual((self.app / "AGENTS.md").read_text("utf-8"), "Look in `../bone-native-0.0.2/docs` and in `..`.\n")
        self.assertTrue(self.old.is_dir())
        self.asked.clear()
        self.assertEqual(self.go("back")[0], 0)
        self.assertEqual(self.asked, [])
        now = self.all()
        self.assertEqual(now.pop("bone.version").split()[0], b"0.0.1")
        self.assertEqual(now, self.before)
        with self.assertRaises(Wrong):
            self.go("back")

    def test_what_does_not_fit_changes_nothing(self):
        self.assertEqual(self.go("0.0.2", well=False)[0], 1)
        self.assertEqual(self.all(), self.before)

    def test_back_when_the_old_one_is_gone(self):
        import shutil
        self.go("0.0.2")
        shutil.rmtree(self.old)
        self.go("back")
        self.assertEqual(move.version_of(move.place(self.app)), "0.0.1")

    def test_another_package_than_the_published_one(self):
        with mock.patch.object(self, "sum", lambda v: "0" * 64), self.assertRaisesRegex(Wrong, "not what was published"):
            self.go("0.0.2")
        self.assertFalse((self.at / "bone-native-0.0.2").exists())
        self.assertEqual(self.all(), self.before)

    def test_a_package_stays_in_its_folder(self):
        for evil in ("../out.txt", "/out.txt", "bone-native-0.0.3/../../out.txt", "other/file"):
            with self.assertRaises(Wrong, msg=evil):
                move.unpack(pack("0.0.3", evil), self.at / "new")
            self.assertFalse((self.at / "new").exists())

    def test_one_line_about_another_version(self):
        def said():
            with contextlib.redirect_stderr(io.StringIO()) as out:
                move.tell(self.app)
            return out.getvalue()
        self.assertEqual(said(), "")
        (self.app / move.FILE).write_text("0.0.1\n", "utf-8")
        self.assertEqual(said().count("\n"), 1)
        self.assertIn("bone-native-0.0.1", said())
        move.remember(self.app)
        self.assertEqual(said(), "")

    def test_what_concerns_an_app(self):
        notes = "**Changed**\n- `v.web` is safer\n- all is new\n\n**New**\n- `v.sketch` draws\n- `BoneShop` can more\n- `true` is a word\n"
        everybody, mine = move.changes(notes, 'v.web("a")', {"BoneShop"})
        self.assertEqual(everybody, ["- all is new"])
        self.assertEqual([line.split("  [")[1] for line in mine], ["v.web]", "BoneShop]"])


if __name__ == "__main__":
    unittest.main()
