"""Tests of tools/setup.py, tools/new.py and tools/github.py: python tools/setup_test.py. They load nothing and leave the PATH of this computer alone."""
import hashlib, io, json, os, pathlib, plistlib, re, subprocess, sys, tarfile, tempfile, unittest, unittest.mock, zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import doctor, github, new, setup

FILES = json.loads(setup.LIST.read_text("utf-8"))


class Setup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.at = pathlib.Path(folder.name).resolve()

    def test_list_is_whole(self):
        for part, systems in FILES.items():
            self.assertIn(part, setup.SAID)
            for system, files in systems.items():
                for file in files if system != "folder" else []:
                    self.assertTrue(file["url"].startswith("https://") and file["size"] > 10000)
                    self.assertRegex(file.get("sha256") or file["sha1"], r"^([0-9a-f]{64}|[0-9a-f]{40})$")
        self.assertIn(doctor.BLOOD, FILES["blood"]["folder"])

    def test_blood_is_at_the_top_of_its_archive_on_macs_and_linux(self):
        with tarfile.open(self.at / "blood.tar.gz", "w:gz") as pack:
            for name in ("blood", "std-store/one"):
                one = tarfile.TarInfo(name)
                one.size, one.mode = 1, 0o755
                pack.addfile(one, io.BytesIO(b"x"))
        setup.unpack("blood", self.at / "blood.tar.gz", self.at / "to")
        setup.finish("blood", self.at / "to")
        self.assertTrue((self.at / "to/bin/blood").is_file() and (self.at / "to/bin/std-store/one").is_file())

    def test_first_step_loads_the_same_python(self):
        windows, unix = ((doctor.ROOT / "tools" / name).read_text("utf-8") for name in ("setup.ps1", "setup.sh"))
        for system, files in FILES["python"].items():
            if system != "folder":
                text = windows if system.startswith("windows") else unix
                self.assertIn(files[0]["url"], text)
                self.assertIn(files[0]["sha256"], text)
        for text in (windows, unix, (doctor.ROOT / "bin/bone.cmd").read_text("utf-8")):
            self.assertIn(FILES["python"]["folder"], text)
        blood = (doctor.ROOT / "tools/get-blood.sh").read_text("utf-8")
        for system in ("linux-x86_64", "macos-arm64"):
            self.assertIn(FILES["blood"][system][0]["sha256"], blood)

    def test_path_of_windows(self):
        old = r"%USERPROFILE%\bin;C:\Tools;;D:\x"
        self.assertEqual(setup.changed(old, r"C:\Bone\bin", True), r"C:\Bone\bin;" + old)
        self.assertEqual(setup.changed(r"c:\bone\BIN" + "\\;" + old, r"C:\Bone\bin", True), r"c:\bone\BIN" + "\\;" + old)
        self.assertEqual(setup.changed(setup.changed(old, r"C:\Bone\bin", True), r"C:\Bone\bin", False), old)
        self.assertEqual(setup.changed("", r"C:\Bone\bin", True), r"C:\Bone\bin")

    def test_path_elsewhere(self):
        file = self.at / ".zshrc"
        file.write_bytes(b"alias a=b")
        with unittest.mock.patch.object(setup, "WINDOWS", False):
            self.assertTrue(setup.on_path("/a b/$x/bin", True, file))
            self.assertFalse(setup.on_path("/a b/$x/bin", True, file))
            self.assertEqual(file.read_text("utf-8"), 'alias a=b\nexport PATH="/a b/\\$x/bin:$PATH"  # Bone Native\n')
            self.assertTrue(setup.on_path("/a b/$x/bin", False, file))
        self.assertEqual(file.read_text("utf-8"), "alias a=b\n")

    def test_wrong_file_is_not_used(self):
        file = {"url": (self.at / "a").as_uri(), "size": 3, "sha256": hashlib.sha256(b"abc").hexdigest()}
        (self.at / "a").write_bytes(b"abc")
        setup.fetch(file, self.at / "b")
        self.assertEqual((self.at / "b").read_bytes(), b"abc")
        (self.at / "a").write_bytes(b"abd")
        with self.assertRaisesRegex(SystemExit, "not the file it should be"):
            setup.fetch(file, self.at / "b")
        self.assertFalse((self.at / "b").exists())

    def test_nothing_lands_outside(self):
        with zipfile.ZipFile(self.at / "a.zip", "w") as pack:
            for name in ("top/in.txt", "top/../../out.txt", "/top/x/../../../out.txt"):
                pack.writestr(name, "x")
        setup.unzip(self.at / "a.zip", self.at / "to")
        with tarfile.open(self.at / "a.tar", "w") as pack:
            for name in ("ok.txt", "../out.txt"):
                one = tarfile.TarInfo(name)
                one.size = 1
                pack.addfile(one, io.BytesIO(b"x"))
        with tarfile.open(self.at / "a.tar") as pack:
            setup.untar(pack, self.at / "to")
        self.assertTrue((self.at / "to/top/in.txt").is_file() and (self.at / "to/ok.txt").is_file())
        self.assertEqual([p.name for p in self.at.rglob("out.txt")], [])

    def test_what_is_there_is_used(self):
        (self.at / "blood-1/bin").mkdir(parents=True)
        (self.at / setup.MARK).write_text(json.dumps({"parts": {"blood": "blood-1", "java": "gone"}}))
        with unittest.mock.patch.dict(os.environ, {"BONE_HOME": str(self.at), "PATH": "x"}, clear=True):
            setup.use()
            self.assertEqual(os.environ["PATH"].split(os.pathsep), [str(self.at / "blood-1/bin"), "x"])
            self.assertNotIn("JAVA_HOME", os.environ)
            os.environ.update({"PATH": "x", "BLOOD": "mine"})
            setup.use()
            self.assertEqual(os.environ["PATH"], "x")

    def make(self, *words):
        done = subprocess.run([sys.executable, str(doctor.ROOT / "tools/new.py"), *map(str, words), "--no-run"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        return done.stdout

    def test_every_starter_becomes_an_app(self):
        # Beside Bone Native, because on Windows both must be on one drive.
        with tempfile.TemporaryDirectory(dir=doctor.ROOT.parent) as folder:
            for starter in new.STARTERS:
                app = pathlib.Path(folder).resolve() / f"my-{starter}"
                said = self.make(app, "--starter", starter)
                self.assertTrue((app / "package.blood").is_file(), said)
                found = re.search(r'path: "([^"]+)"', (app / "package.blood").read_text("utf-8"))[1]
                self.assertEqual((app / found).resolve(), doctor.ROOT / "bone")
                self.assertEqual(plistlib.loads((app / "Info.plist").read_bytes())["CFBundleIdentifier"], f"com.example.my{starter}")
                self.assertIn("test ", (app / "app_tests.blood").read_text("utf-8"))
                self.assertEqual((app / "bone.version").read_text("utf-8").splitlines()[0], doctor.VERSION)
                if not github.top(app.parent):
                    self.assertTrue((app / ".github/workflows/build.yml").is_file())
        self.assertEqual(sorted(new.STARTERS), sorted(p.name for p in (doctor.ROOT / "tools/starters").iterdir()))

    def test_files_for_github(self):
        app = self.at / "apps/tea"
        app.mkdir(parents=True)
        (self.at / ".git").mkdir()
        self.assertEqual(github.top(app), self.at)
        self.assertEqual(github.write(app, self.at), [])
        file = self.at / ".github/workflows/build-apps-tea.yml"
        self.assertIn("APP: 'apps/tea'", file.read_text("utf-8"))
        file.write_text("mine")
        self.assertEqual(github.write(app, self.at), [".github/workflows/build-apps-tea.yml"])
        self.assertEqual(file.read_text("utf-8"), "mine")
        self.assertEqual(github.write(app, self.at, again=True), [])

    def test_secrets_only_in_the_last_job(self):
        flow = (github.HERE / "build.yml").read_text("utf-8")
        before, last = flow.split("\n  testflight:\n")
        self.assertNotIn("secrets.", before.split("\njobs:\n")[1])
        self.assertIn("if: github.event_name == 'workflow_dispatch' && inputs.testflight", last)
        self.assertNotIn("pull_request_target", flow)
        self.assertNotRegex("".join(re.findall(r"run: .*|          .*", last)).replace("${{ secrets", ""), r"run:.*\$\{\{ secrets")
        for used in re.findall(r"uses: (\S+)", flow):
            self.assertRegex(used, r"@[0-9a-f]{40}$")


if __name__ == "__main__":
    unittest.main()
