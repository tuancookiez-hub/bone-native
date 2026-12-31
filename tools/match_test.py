"""Tests of tools/match.py, with small made pictures and without a phone, a browser or Blood: python tools/match_test.py"""
import json, os, pathlib, sys, tempfile, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import match, png

WHITE, BLACK, BLUE = (255, 255, 255), (0, 0, 0), (47, 111, 237)


def picture(boxes, wide=20, high=20, paper=WHITE):
    """Rows of colors with boxes on them: left, top, width, height, color."""
    rows = [[paper] * wide for _ in range(high)]
    for x, y, w, h, color in boxes:
        for j in range(y, y + h):
            rows[j][x:x + w] = [color] * w
    return rows


def view(text, x=20.0, y=100.0, w=80.0, h=20.0, lines=1, kind="text"):
    return {"kind": kind, "text": text, "x": x, "y": y, "w": w, "h": h, "lines": lines}


def side(*views, **screen):
    return {"screen": {"w": 100.0, "h": 200.0, "scale": 1.0, "top": 10.0, "bottom": 0.0, "letters": 1.0, "dark": False, **screen}, "views": list(views)}


class Match(unittest.TestCase):
    def test_places(self):
        phone = side(view("One"), view("Two", y=130.0))
        near = match.layout(phone, side(view("One", x=22.0), view("Two", y=128.0)))
        self.assertEqual((near["frames"], near["lines"], near["wrong"]), (1.0, 1.0, []))
        far = match.layout(phone, side(view("One"), view("Two", y=132.5)))
        self.assertEqual((far["frames"], far["sizes"]), (0.5, 1.0))
        self.assertEqual(far["wrong"], ["Two: y 130 and 132.5"])

    def test_lines(self):
        got = match.layout(side(view("Short"), view("Long", lines=3, h=60.0)), side(view("Short"), view("Long", lines=4, h=80.0)))
        self.assertEqual((got["lines"], got["long"], got["frames"]), (0.5, 0.0, 0.5))
        self.assertIsNone(match.layout(side(view("Short")), side(view("Short")))["long"])

    def test_what_one_side_lacks_is_wrong(self):
        got = match.layout(side(view("Here"), view("", kind="switch")), side(view("Here"), view("There")))
        self.assertEqual((got["views"], got["texts"]), (3, 2))
        self.assertAlmostEqual(got["frames"], 1 / 3)
        self.assertEqual(got["lines"], 0.5)

    def test_same_words_twice_and_outside(self):
        # The first belongs to the first. What is below the screen counts nowhere.
        got = match.layout(side(view("Go"), view("Go", y=150.0), view("Below", y=900.0)), side(view("Go"), view("Go", y=150.0)))
        self.assertEqual((got["views"], got["frames"]), (2, 1.0))

    def test_pictures(self):
        one = picture([(4, 4, 6, 6, BLACK)])
        self.assertEqual(match.differ(one, one)[0], 1.0)
        self.assertEqual(match.differ(one, picture([(5, 5, 6, 6, BLACK)]))[0], 1.0)       # one dot away
        self.assertEqual(match.differ(one, picture([]))[0], 0.0)                         # the empty paper does not help
        self.assertEqual(match.differ(one, picture([(4, 4, 6, 6, BLUE)]))[0], 0.0)
        self.assertLess(match.differ(one, picture([(12, 12, 6, 6, BLACK)]))[0], 0.05)
        self.assertEqual(match.differ(one, picture([(4, 4, 6, 6, (20, 20, 20))]))[0], 1.0)

    def test_other_paper(self):
        self.assertEqual(match.differ(picture([]), picture([], paper=BLACK))[0], 0.0)
        self.assertEqual(match.differ(picture([], paper=BLACK), picture([], paper=BLACK))[0], 1.0)

    def test_both_ends_are_left_out(self):
        clock = picture([(2, 1, 4, 2, BLACK), (4, 8, 4, 4, BLACK), (8, 18, 4, 1, BLACK)])
        good, shown = match.differ(clock, picture([(4, 8, 4, 4, BLACK)]), 4, 3)
        self.assertEqual(good, 1.0)
        self.assertEqual((shown.width, shown.height), (20, 20))

    def test_apples_colors(self):
        turn = match.from_p3()
        self.assertEqual((turn(WHITE), turn(BLACK)), (WHITE, BLACK))
        # The red DC283C, as Apple writes it down in Display P3.
        self.assertTrue(match.alike(turn((202, 56, 64)), (220, 40, 60)), turn((202, 56, 64)))

    def test_reports(self):
        whole = 'page cards\n{"w":402}\n{"kind":"text"}\nend 2'
        self.assertEqual(match.read_told(whole), ("cards", {"w": 402}, [{"kind": "text"}]))
        for part in ("", "page cards", whole[:-5], whole.replace("end 2", "end 3"), whole.replace('"}', '"')):
            self.assertIsNone(match.read_told(part), part)
        log = "--------- beginning of main\n" + "".join(f"match 1 {line}\nsomething else\n" for line in whole.split("\n")) + "match 2 page list\nmatch 2 {}\n"
        # The second one has not come to its end yet.
        self.assertEqual(match.last_told(log)[0], "cards")
        self.assertIsNone(match.last_told("nothing"))

    def test_the_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            at = pathlib.Path(folder)
            for name, shift in (("phone", 0), ("browser", 0), ("other", 30)):
                (at / name).mkdir()
                match.write_page(at / name, "cards", side()["screen"], [view("One", x=20.0 + shift)])
                rows = picture([(20 + shift, 100, 40, 20, BLUE)], 100, 200)
                png.write(png.Png(100, 200, [bytearray(b"".join(bytes((*d, 255)) for d in r)) for r in rows]), at / name / "cards.png")
            same = match.compare(at / "phone", at / "browser", at / "same")
            self.assertEqual((same["score"], len(same["pages"])), (100.0, 1))
            other = match.compare(at / "phone", at / "other", at / "worse")
            # The lines are right, the place is not, and a quarter of the boxes lies on the other.
            self.assertTrue(30.0 <= other["score"] < 45.0, other["score"])
            self.assertEqual(json.loads((at / "worse/score.json").read_text("utf-8"))["score"], other["score"])
            shown = (at / "worse/index.html").read_text("utf-8")
            for file in ("cards-first.png", "cards-second.png", "cards-difference.png"):
                self.assertTrue((at / "worse" / file).is_file())
                self.assertIn(file, shown)
            (at / "other/cards.png").unlink()
            lost = match.compare(at / "phone", at / "other", at / "lost", ["cards"])
            self.assertEqual((lost["score"], lost["pages"][0]["lost"]), (0.0, True))

    def test_the_formula(self):
        self.assertAlmostEqual(sum(match.PARTS.values()), 1.0)
        self.assertEqual(match.score({"frames": 0.5, "lines": 1.0, "picture": 0.0}), 50.0)

    def test_pages(self):
        self.assertIn("paragraphs", match.pages())
        self.assertEqual(match.pages(["list", "text"]), ["text", "list"])
        with self.assertRaises(SystemExit):
            match.pages(["nowhere"])


if __name__ == "__main__":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    unittest.main()
