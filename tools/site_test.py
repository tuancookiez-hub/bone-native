"""Tests of tools/site.py: Markdown, colored code and links. They need neither Blood nor a browser: python tools/site_test.py"""
import pathlib, tempfile, unittest

# Python has a module named `site` of its own, so this one is loaded by its place.
import importlib.util, sys
HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bone_site", HERE / "site.py")
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)


class Markdown(unittest.TestCase):
    def test_text(self):
        self.assertEqual(site.markdown("A **bold `x*`** and *soft* `<b>` & more"), "<p>A <strong>bold <code>x*</code></strong> and <em>soft</em> <code>&lt;b&gt;</code> &amp; more</p>")
        self.assertEqual(site.markdown("2 * 3 * 4 and snake_case_name"), "<p>2 * 3 * 4 and snake_case_name</p>")
        self.assertEqual(site.markdown("`` a`b `` and \\*"), "<p><code>a`b</code> and *</p>")

    def test_links(self):
        self.assertEqual(site.markdown("[`a` b](c.md#d)", str.upper), '<p><a href="C.MD#D"><code>a</code> b</a></p>')
        self.assertEqual(site.markdown("`[no](link.md)`", lambda to: self.fail()), "<p><code>[no](link.md)</code></p>")

    def test_headings(self):
        heads = []
        out = site.markdown("# One\n\n## `v.list`, and more?\n\n## One\n\n### 5. Show the list", headings=heads)
        self.assertEqual([h[1] for h in heads], ["one", "vlist-and-more", "one-1", "5-show-the-list"])
        self.assertIn('<h2 id="one-1">', out)

    def test_lists(self):
        self.assertEqual(site.markdown("- a\n  b\n  - c\n- d"), "<ul><li>a\nb\n<ul><li>c</li></ul></li><li>d</li></ul>")
        self.assertEqual(site.markdown("text\n\n1. a\n\n2. b\n\nend"), "<p>text</p>\n<ol><li>a</li><li>b</li></ol>\n<p>end</p>")
        self.assertIn("<pre", site.markdown("- a\n\n  ```sh\n  bone new\n  ```\n- b").split("</li>")[0])

    def test_table(self):
        out = site.markdown("| a | b |\n|---|:-:|\n| `x | y` | 2 \\| 3 |\n| only |\n\nafter")
        self.assertIn("<td><code>x | y</code></td><td>2 | 3</td>", out)
        self.assertIn("<td>only</td><td></td>", out)
        self.assertTrue(out.endswith("<p>after</p>"))

    def test_code_stays_as_it_is(self):
        text = 'v.text("a", "${if x { "}" } else { "\\"" }} <b>", s) // **no** [x](y)\n\n# no heading'
        self.assertEqual(site.bare(site.markdown(f"```blood\n{text}\n```")), text)
        with self.assertRaises(site.Broken):
            site.markdown("```blood\nwithout an end")

    def test_every_page_keeps_its_code(self):
        """The coloring may not lose or change a letter of any example."""
        for path in [*(site.ROOT / "examples").glob("*/*.blood"), *(site.ROOT / "bone").glob("*.blood")]:
            text = path.read_text("utf-8")
            self.assertEqual(site.bare(site.blood(text)), text, path.name)

    def test_colors(self):
        self.assertIn('<i class="k">pub</i> <i class="k">fn</i> <i class="f">on</i>(', site.blood("pub fn on("))
        self.assertIn('<i class="s">"a ${</i>s.<i class="f">len</i>()<i class="s">} b"</i>', site.blood('"a ${s.len()} b"'))


class Links(unittest.TestCase):
    def test_where_a_link_goes(self):
        link = site.linker("docs/guide/lists.md", "guide/lists.html")
        self.assertEqual(link("gestures.md#zoom"), "gestures.html#zoom")
        self.assertEqual(link("README.md"), "index.html")
        self.assertEqual(link("#a-chat"), "#a-chat")
        self.assertEqual(link("../../examples/list/app.blood"), "../examples/list.html")
        self.assertEqual(link("../../kits/README.md"), site.GITHUB + "/blob/main/kits/README.md")
        self.assertEqual(link("https://example.com/a.md"), "https://example.com/a.md")
        for wrong in ("nothing.md", "gestures.md#nothing", "#nothing", "../../../outside.md"):
            with self.assertRaises(site.Broken, msg=wrong):
                link(wrong)

    def test_a_broken_link_is_found(self):
        with tempfile.TemporaryDirectory() as folder:
            out = pathlib.Path(folder)
            site.put(out / "a/b.html", '<p id="x"><a href="../c.html#y">1</a><a href="#x">2</a><a href="https://example.com">3</a><img src="../p.png">')
            site.put(out / "c.html", '<p id="y"><a href="a/b.html#x">1</a>')
            site.put(out / "p.png", "")
            self.assertEqual(site.check(out), [])
            site.put(out / "c.html", '<p id="z"><p id="z"><a href="d.html">1</a><a href="/a/b.html">2</a><script src="https://example.com/x.js"></script>')
            said = "\n".join(site.check(out))
            for part in ("../c.html#y names a place", "d.html leads nowhere", "is not relative", "another server", "two things have the name z"):
                self.assertIn(part, said)

    def test_a_module_without_names(self):
        head, code, name = b"\0asm\1\0\0\0", b"\x0a\x02\x01\x00", b"\x00\x03\x01ab"
        self.assertEqual(site.small(head + name + code + name), head + code)


if __name__ == "__main__":
    unittest.main()
