"""python tools/fits_test.py: what `bone check` says about phones, without building anything."""
import pathlib, plistlib, tempfile, unittest

import fits


class Fits(unittest.TestCase):
    def said(self, info, parts=""):
        with tempfile.TemporaryDirectory() as folder:
            app = pathlib.Path(folder)
            (app / "package.blood").write_text('Package { name: "app" }\n', "utf-8")
            (app / "Info.plist").write_bytes(plistlib.dumps(info))
            return fits.needs(app, parts)

    def test_every_phone_of_the_preview_is_known(self):
        phones = fits.phones()
        self.assertEqual({p["kind"] for p in phones}, {"iphone", "android"})
        self.assertGreater(len(phones), 20)
        for p in phones:
            self.assertLessEqual(p["oldest"], p["newest"], p["name"])

    def test_an_app_that_asks_for_nothing_fits_everywhere(self):
        self.assertFalse(any(self.said({}).values()))

    def test_an_alarm_needs_ios_26(self):
        said = self.said({"BoneAlarm": True})
        self.assertEqual([s["level"] for s in said["iphone-13"]], ["some"])
        self.assertEqual(said["iphone-17"], [])
        self.assertEqual(said["pixel-10"], [])

    def test_the_camera_needs_a_reason_on_an_iphone_only(self):
        said = self.said({"BoneCamera": True})
        self.assertEqual([s["level"] for s in said["iphone-17"]], ["fix"])
        self.assertEqual(said["galaxy-s25"], [])
        self.assertEqual(self.said({"BoneCamera": True, "NSCameraUsageDescription": "For codes."})["iphone-17"], [])

    def test_shaders_are_missing_on_old_androids(self):
        said = self.said({}, "pub const HAS_SHADE: bool = true\n")
        self.assertEqual([s["level"] for s in said["android-small"]], ["some"])
        self.assertEqual(said["pixel-8"], [])


if __name__ == "__main__":
    unittest.main()
