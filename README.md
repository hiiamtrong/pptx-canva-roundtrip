# pptx-canva-roundtrip

A Claude skill for moving a presentation between PowerPoint (`.pptx`) and Canva in **either direction**, and for measuring what the conversion lost instead of guessing.

Neither direction is lossless. Most slide skills build decks and stop. This one adds the missing half: a checker that lists the features Canva may drop on import, and a differ that reports what a Canva export actually lost, slide by slide.

## What it does

| Direction | Steps |
| --- | --- |
| PPTX to Canva | Build or edit the deck, `lint` it for risky features, import into Canva, then compare page count, text and fonts |
| Canva to PPTX | Check supported export formats, export, `diff` against the original, then re-add motion in PowerPoint |

`scripts/pptx_compat.py` is standard library only, so it runs in the Claude app sandbox as well as in Claude Code.

```bash
# features Canva may not import, with slide numbers; exit 1 when any risk
python3 -I scripts/pptx_compat.py lint deck.pptx

# slide count changes, words, features, pictures and fonts lost; exit 1 when anything was lost
python3 -I scripts/pptx_compat.py diff original.pptx exported-from-canva.pptx
```

## Install

### Claude app (claude.ai and desktop)

1. Download [`dist/pptx-canva-roundtrip.zip`](dist/pptx-canva-roundtrip.zip).
2. Turn on **Settings, Capabilities, Code execution and file creation**.
3. Open **Settings, Skills** (or **[Customize, Skills](https://claude.ai/customize/skills)**) and upload the ZIP.
4. Enable the skill if it arrives switched off.

The ZIP holds the skill folder at its root, which is what the app expects. Custom skills are personal to your account.

### Claude Code, as a plugin

```bash
/plugin marketplace add hiiamtrong/pptx-canva-roundtrip
/plugin install pptx-canva-roundtrip@pptx-canva-roundtrip-skills
```

### Claude Code, as a plain skill

```bash
git clone https://github.com/hiiamtrong/pptx-canva-roundtrip.git /tmp/pptx-canva-roundtrip
cp -r /tmp/pptx-canva-roundtrip/skills/pptx-canva-roundtrip ~/.claude/skills/
```

Companion skill: [`pptx` from anthropics/skills](https://github.com/anthropics/skills/tree/main/skills/pptx) for creating, editing, validating and rendering `.pptx`. This skill's Canva checks assume it for authoring and rendering.

## Going into Canva needs a manual upload, unless you approve hosting

Canva's MCP tool `import-design-from-url` only accepts a **public HTTPS URL** and explicitly does not take local, private or agent-generated files. So the skill's default is: you upload the file in Canva and paste back the design link. The MCP route is used only when you approve putting that specific file on a public URL, and the skill removes it afterwards.

## What to expect, and how sure it is

| Item | PPTX to Canva | Canva to PPTX | Basis |
| --- | --- | --- | --- |
| Text, shapes, pictures | Imported as editable parts | Mostly kept and editable | Canva help snippets, not read in full |
| Fonts, line wrapping | May be substituted | May need installing, wrapping can change | Canva help snippets |
| 3D, WordArt, pattern fills | May not import | not known | Canva upload-requirements page text |
| Charts, SmartArt | Reported unsupported | Unknown | Search summary only |
| Transitions, animations | Assume lost | Do not carry | Canva help snippets |
| Video, audio | Unknown | Do not carry | Canva help snippets |
| Notes, masters, layouts | Unknown | Unknown | No source found |

Canva's help pages return HTTP 403 to automated fetches, so most rows come from search snippets and the table says so. Unknown rows are answered by running `lint` and `diff` on a real deck.

## Verification status

- Unit tests: `python3 -I skills/pptx-canva-roundtrip/scripts/test_pptx_compat.py` (6 tests, standard library).
- Real files: tested on two `.pptx` decks produced by other tools, and on a LibreOffice round trip as a stand-in.
- Not tested: a real Canva import or export. The Canva MCP calls follow canva.dev tool documentation read on 2026-11-27 and were never executed, because no Canva connector was configured where this was written. Confirm tool parameters from the live schema on first use.

## Known limits

- `diff` compares the **set** of words per slide, picture counts, per-slide feature flags and fonts. It does not compare layout, colour, word order or duplicates. Always compare rendered images too.
- The checker reads `.pptx` XML with `xml.etree.ElementTree`. Run it on files you trust or files you exported yourself.
- Rendering and PDF conversion need LibreOffice and `pdftoppm`, which are available in Claude Code but may not be in the Claude app sandbox.

## License

MIT. See [LICENSE](LICENSE).
