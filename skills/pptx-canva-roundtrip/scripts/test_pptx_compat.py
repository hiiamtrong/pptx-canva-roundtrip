import contextlib
import io
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pptx_compat as pc

REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"


def slide_xml(text, extra="", pics=0, font=None):
    run = f'<a:rPr><a:latin typeface="{font}"/></a:rPr>' if font else ""
    pic = "<p:pic></p:pic>" * pics
    return (
        '<p:sld xmlns:a="a" xmlns:p="p"><p:cSld><p:spTree>'
        f"<p:sp><p:txBody><a:p><a:r>{run}<a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp>{pic}"
        f"</p:spTree></p:cSld>{extra}</p:sld>"
    )


def make_pptx(path, slides, order=None):
    order = order or list(range(1, len(slides) + 1))
    with zipfile.ZipFile(path, "w") as z:
        ids = "".join(f'<p:sldId id="{255 + n}" r:id="rId{n}"/>' for n in order)
        z.writestr(
            "ppt/presentation.xml",
            '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<p:sldIdLst>{ids}</p:sldIdLst></p:presentation>",
        )
        rels = "".join(f'<Relationship Id="rId{n}" Type="{TYPE}slide" Target="slides/slide{n}.xml"/>' for n in range(1, len(slides) + 1))
        z.writestr("ppt/_rels/presentation.xml.rels", f'<Relationships xmlns="{REL_NS}">{rels}</Relationships>')
        for n, (xml, rel_types) in enumerate(slides, 1):
            z.writestr(f"ppt/slides/slide{n}.xml", xml)
            rel = "".join(f'<Relationship Id="r{i}" Type="{TYPE}{t}" Target="x"/>' for i, t in enumerate(rel_types))
            z.writestr(f"ppt/slides/_rels/slide{n}.xml.rels", f'<Relationships xmlns="{REL_NS}">{rel}</Relationships>')


def run(fn, *paths):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = fn(*paths)
    return code, out.getvalue()


class PptxCompatTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def path(self, name):
        return os.path.join(self.dir.name, name)

    def test_slides_follow_presentation_order_not_file_names(self):
        make_pptx(self.path("a.pptx"), [(slide_xml("alpha"), []), (slide_xml("beta"), [])], order=[2, 1])
        words = [s["words"] for s in pc.load(self.path("a.pptx"))["slides"]]
        self.assertEqual(words, [{"beta"}, {"alpha"}])

    def test_lint_flags_transition_and_chart_with_slide_numbers(self):
        make_pptx(self.path("a.pptx"), [(slide_xml("one"), []), (slide_xml("two", "<p:transition/>"), ["chart"])])
        code, out = run(pc.lint, self.path("a.pptx"))
        self.assertEqual(code, 1)
        self.assertIn("RISK: transition on slide(s) [2]", out)
        self.assertIn("RISK: chart on slide(s) [2]", out)

    def test_lint_passes_clean_deck_and_ignores_notes(self):
        make_pptx(self.path("a.pptx"), [(slide_xml("one", font="Arial"), ["notesSlide"])])
        code, out = run(pc.lint, self.path("a.pptx"))
        self.assertEqual(code, 0)
        self.assertIn("fonts: Arial", out)

    def test_diff_reports_text_feature_picture_and_font_losses(self):
        make_pptx(self.path("a.pptx"), [(slide_xml("hello world", "<p:transition/>", pics=1, font="Calibri"), ["notesSlide"])])
        make_pptx(self.path("b.pptx"), [(slide_xml("hello", font="Canva Sans"), [])])
        code, out = run(pc.diff, self.path("a.pptx"), self.path("b.pptx"))
        self.assertEqual(code, 1)
        for expected in ("text missing: world", "lost: notes, transition", "pictures 1 -> 0", "removed: ['Calibri']", "added: ['Canva Sans']"):
            self.assertIn(expected, out)

    def test_diff_reports_slide_count_change(self):
        make_pptx(self.path("a.pptx"), [(slide_xml("one"), []), (slide_xml("two"), [])])
        make_pptx(self.path("b.pptx"), [(slide_xml("one"), [])])
        code, out = run(pc.diff, self.path("a.pptx"), self.path("b.pptx"))
        self.assertEqual(code, 1)
        self.assertIn("slide count 2 -> 1", out)

    def test_diff_of_identical_decks_is_clean(self):
        make_pptx(self.path("a.pptx"), [(slide_xml("one"), [])])
        code, _ = run(pc.diff, self.path("a.pptx"), self.path("a.pptx"))
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
