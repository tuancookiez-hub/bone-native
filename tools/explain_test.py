"""python tools/explain_test.py: the lines for the usual mistakes, with what Blood really wrote about each of them (tools/explain_said.json).

To write that file anew for another Blood: make the mistake in an app and take the output of `blood check --all-errors` as it is."""
import json, pathlib, re, sys, unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import explain

SAID = json.loads((pathlib.Path(__file__).resolve().parent / "explain_said.json").read_text("utf-8"))
# What the lines must have in them. The mistakes that are not here Blood explains well enough itself.
WANTS = {
    "closure without names": "{ mut v =>", "message not handled": ".Clear => {}", "message unknown": "`pub enum Msg`", "message without dot": ".Add", "without bone": "bone.Style", "bone name wrong": "bone.BODY",
    "whole number": "12.0", "style field": "background", "number as text": "${s.count}", "single quotes": "Only this one counts", "missing bracket": "line 32", "missing brace": "} is missing", "quote not closed": "a text",
    "needs clone": ".clone()", "state in draw": "`on`", "cmds in draw": "`draw` shows", "v in on": "`draw`", "fetch closure": "{ move r =>", "null": "Option", "question mark": "Only this one counts",
    "else without braces": "braces", "equals once": "==", "three equals": "==", "enumerate": "0..list.len()", "view method": "v.label takes 1", "view method unknown": "v.col", "style forgotten": "key, text, s", "print": "cmds.log",
    "untyped number": "u32 = 0", "empty list": "Vec<str>", "field without value": "give busy one", "no sound": "Sound.step", "failure": "?? 0", "option": ".Some", "unknown variable": "s.cuont", "loop change": "mut list",
    "color text": "bone.rgb", "color number": "bone.rgb", "type annot missing": "Vec<Item>", "arrow": "=>", "msg payload": ".Tick(..)", "list type": "Vec<Item>",
    "test: twin": "first text", "test: path": "t.sketch()", "test: call": "cmds.play()", "test: reply": "nothing to answer", "test: list": "asks for place 3",
}


class Explain(unittest.TestCase):
    def test_each_mistake_has_its_lines(self):
        for name, words in WANTS.items():
            with self.subTest(name):
                self.assertIn(words, explain.explain(SAID[name]))

    def test_no_line_of_the_table_is_dead(self):
        texts = "\n".join(SAID.values())
        dead = [pattern for pattern, _ in explain.MISTAKES if not re.search(pattern, texts)]
        # These two are not in the file: the first needs `cmds` and a wrong name, the second a number below 0.
        self.assertEqual([d for d in dead if "bone\\.Cmds<" not in d and "integer_overflow" not in d], [])

    def test_the_first_mistake_and_not_those_that_follow(self):
        lines = explain.explain(SAID["let mut"]).splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn("app.blood, line 16", lines[0])

    def test_nothing_is_said_about_what_nobody_knows(self):
        self.assertEqual(explain.explain(""), "")
        self.assertEqual(explain.explain("ok: check"), "")
        self.assertEqual(explain.explain("[check] rejected something_new: no idea (app.on) at app.blood:3:4 (expr 1)"), "")
        self.assertEqual(explain.below("ok"), "")

    def test_what_a_call_takes_is_read_from_the_framework(self):
        self.assertEqual([p.split(":")[0] for p in explain.calls("View")["button"]], ["key", "label", "msg", "s"])
        self.assertEqual([p.split(":")[0] for p in explain.calls("View")["fetch"]], ["key", "req", "send"])
        for better in explain.VIEWS.values():
            self.assertIn(better, explain.calls("View"))
        for better in explain.FIELDS.values():
            for one in re.findall(r"[a-z_]{3,}", better.split(":")[0].replace(" and ", " ")):
                self.assertIn(one, explain.fields("Style"))


if __name__ == "__main__":
    unittest.main()
