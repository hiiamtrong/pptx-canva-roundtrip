#!/usr/bin/env python3
import html
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

USAGE = "usage: pptx_compat.py lint deck.pptx | pptx_compat.py diff before.pptx after.pptx"
NS_R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
NS_SLDID = "{http://schemas.openxmlformats.org/presentationml/2006/main}sldId"

XML_FEATURES = {
    "transition": r"<p:transition\b",
    "animation": r"<p:timing\b",
    "wordart": r'<a:prstTxWarp prst="(?!textNoShape")',
    "3d": r"extrusionH=|<a:bevel[TB]\b|model3d",
    "pattern fill": r"<a:pattFill\b",
}
REL_FEATURES = {
    "chart": ("/chart",),
    "smartart": ("/diagramData",),
    "media": ("/video", "/audio", "/media"),
    "ole object": ("/oleObject",),
    "notes": ("/notesSlide",),
}
LINT_FEATURES = [*XML_FEATURES, *(f for f in REL_FEATURES if f != "notes")]


def load(path):
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        rels = {r.attrib["Id"]: r.attrib["Target"] for r in ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))}
        order = [rels[s.attrib[NS_R]] for s in ET.fromstring(z.read("ppt/presentation.xml")).iter(NS_SLDID)]
        fonts = set()
        for n in names:
            if re.fullmatch(r"ppt/theme/theme\d+\.xml", n):
                fonts |= set(re.findall(r'<a:(?:major|minor)Font>\s*<a:latin typeface="([^"]+)"', z.read(n).decode("utf8")))
        slides = []
        for target in order:
            part = target.lstrip("/") if target.startswith("/") else "ppt/" + target
            xml = z.read(part).decode("utf8")
            rel_part = part.replace("slides/", "slides/_rels/") + ".rels"
            rel_types = re.findall(r'Type="([^"]+)"', z.read(rel_part).decode("utf8")) if rel_part in names else []
            feats = {f for f, rx in XML_FEATURES.items() if re.search(rx, xml)}
            feats |= {f for f, needles in REL_FEATURES.items() if any(n in t for t in rel_types for n in needles)}
            fonts |= {f for f in re.findall(r'<a:latin typeface="([^"]+)"', xml) if not f.startswith("+")}
            text = " ".join(html.unescape(t) for t in re.findall(r"<a:t>([^<]*)</a:t>", xml))
            slides.append({
                "feats": feats,
                "words": set(re.findall(r"\w+", text.lower())),
                "elements": len(re.findall(r"<p:(?:sp|pic|graphicFrame|grpSp|cxnSp)[ >]", xml)),
                "pictures": len(re.findall(r"<p:pic[ >]", xml)),
            })
    return {"slides": slides, "fonts": fonts}


def lint(path):
    deck = load(path)
    total = sum(s["elements"] for s in deck["slides"])
    print(f"{len(deck['slides'])} slides, {total} elements, fonts: {', '.join(sorted(deck['fonts'])) or 'none found'}")
    risks = 0
    for feat in LINT_FEATURES:
        hit = [i + 1 for i, s in enumerate(deck["slides"]) if feat in s["feats"]]
        if hit:
            risks += 1
            print(f"RISK: {feat} on slide(s) {hit}")
    return 1 if risks else 0


def diff(before, after):
    a, b = load(before), load(after)
    lost = []
    if len(a["slides"]) != len(b["slides"]):
        lost.append(f"slide count {len(a['slides'])} -> {len(b['slides'])}")
    for i, (x, y) in enumerate(zip(a["slides"], b["slides"]), 1):
        if missing := sorted(x["words"] - y["words"]):
            lost.append(f"slide {i} text missing: {', '.join(missing[:8])}{' ...' if len(missing) > 8 else ''}")
        if gone := sorted(x["feats"] - y["feats"]):
            lost.append(f"slide {i} lost: {', '.join(gone)}")
        if y["pictures"] < x["pictures"]:
            lost.append(f"slide {i} pictures {x['pictures']} -> {y['pictures']}")
    print(f"fonts removed: {sorted(a['fonts'] - b['fonts'])}  added: {sorted(b['fonts'] - a['fonts'])}")
    for item in lost:
        print("LOST:", item)
    return 1 if lost else 0


if __name__ == "__main__":
    cmd, files = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    if cmd == "lint" and len(files) == 1:
        sys.exit(lint(*files))
    if cmd == "diff" and len(files) == 2:
        sys.exit(diff(*files))
    sys.exit(USAGE)
