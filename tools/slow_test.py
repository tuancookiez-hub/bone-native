"""python tools/slow_test.py: what `bone slow` makes of the lines that tools/slow.blood writes. The run itself needs Blood and is not in here."""
import pathlib, struct, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import slow


def page(name, views=20, hidden=0, best=100_000, frames=0, timers=0):
    return "\t".join(["page", name, name.title(), *map(str, (views, hidden, 0, best, frames, timers))])


class Slow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.assets = pathlib.Path(folder.name)

    def found(self, *lines):
        return [f"{what} {do}" for _, what, do in slow.advice(slow.read("\n".join(lines))[0], self.assets)]

    def test_a_light_app_hears_nothing(self):
        self.assertEqual(self.found(page("home"), "rows\thome\tpage\trow#\t14\t0\t30", "did\thome\tpage/add\t5\t20\t1", "end\t3\t0"), [])

    def test_the_worst_comes_first(self):
        found = self.found(page("home", views=611), "every\thome\t100", "rows\thome\tpage\trow#\t300\t0\t610", page("still", views=40, frames=120))
        self.assertEqual(len(found), 3)
        self.assertIn("10 drawings", found[0])
        self.assertIn("v.list", found[1])
        self.assertIn("60 times in a second", found[2])

    def test_rows_on_two_pages_are_told_once(self):
        row = "\tpage/all\trow#\t50\t1\t100"
        self.assertEqual(len(self.found(page("a"), "rows\ta" + row, page("b"), "rows\tb" + row)), 1)

    def test_time_counts_only_when_it_is_long(self):
        self.assertEqual(self.found(page("a", best=3_900_000)), [])
        self.assertIn("5.0 ms", self.found(page("a", best=5_000_000))[0])

    def test_a_large_picture_keeps_its_shape(self):
        (self.assets / "big.png").write_bytes(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR" + struct.pack(">II", 3000, 2000))
        found = self.found(page("a"), "picture\ta\tpage/big\tbig.png\t100\t100")
        self.assertEqual(len(found), 1)
        self.assertIn("450 x 300 dots are enough", found[0])
        self.assertEqual(self.found(page("a"), "picture\ta\tpage/big\tbig.png\t440\t900"), [])

    def test_dots_of_a_jpeg(self):
        file = self.assets / "a.jpg"
        file.write_bytes(b"\xff\xd8\xff\xe0\0\4ab\xff\xc0\0\x11\x08" + struct.pack(">HH", 200, 300) + b"\3")
        self.assertEqual(slow.dots(file), (300, 200))
        file.write_bytes(b"nothing")
        self.assertIsNone(slow.dots(file))

    def test_what_was_pressed_last_is_known_when_it_stops(self):
        pages, last, end = slow.read("\n".join([page("a"), "press\ta\tpage/stop"]))
        self.assertEqual((list(pages), last, end), (["a"], "page/stop", None))


if __name__ == "__main__":
    unittest.main()
