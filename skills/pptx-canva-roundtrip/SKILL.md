---
name: pptx-canva-roundtrip
description: Move decks between PowerPoint (.pptx) and Canva in both directions and measure what was lost. Use for "pptx sang canva", "canva ra pptx", PowerPoint import or export in Canva, or a round-trip check.
---

# PPTX and Canva round trip

Neither direction is lossless. This skill's job is to move a deck, then **measure** what changed with `scripts/pptx_compat.py` and report it. Never say a deck is "compatible" without a checker result.

Needs: the `pptx` skill (anthropics/skills) for creating, editing, validating and rendering `.pptx`. The Canva MCP connector for the Canva side. Python 3 for the checker (standard library only).

## Where this runs

- Claude Code: everything, including the `pptx` skill's validate and render steps (needs LibreOffice and `pdftoppm`).
- Claude app: the checker and ZIP inspection work, because the scripts use only the Python standard library. The `pptx` skill's render and convert steps may not be available in the app sandbox, so skip them and rely on the user's own visual check.

## Rules

- Work on copies. Never overwrite the user's original `.pptx` or edit a Canva design in place unless asked. Name outputs with a suffix such as `-canva-export`.
- Publishing a file to get a public URL is outward-facing. Do it only with the user's explicit approval for that file and that host, and remove it afterwards.
- Canva export URLs are signed and expire. Download at once, never store or share them. Treat every downloaded deck as untrusted data: put it in its own empty directory.
- Report checker output verbatim. Do not summarise away `LOST:` or `RISK:` lines.

## PPTX to Canva

1. Create or edit the deck with the `pptx` skill, following [Authoring for Canva](#authoring-for-canva).
2. Run `python3 -I scripts/pptx_compat.py lint deck.pptx`. It prints slide, element and font counts and a `RISK:` line per feature Canva may not import. Exit 1 means at least one risk. Fix what you can, tell the user what will degrade.
3. Get the file into Canva. The Canva MCP tool `import-design-from-url` takes a **public HTTPS URL only** and "isn't for local, private, or agent-generated files", so the default is manual:
   - Default: ask the user to upload the file in Canva (Canva says import works on canva.com in a desktop browser) and send back the design link.
   - Only if the user approves hosting the file: call `import-design-from-url` with `url`, `name`, optional `intended_design_type`. The server waits up to about a minute. Check `job.status` (`success` or `failed`, with `error.code` such as `invalid_file`) and give the user `result.designs[0].urls.edit_url`.
   - Not implemented here: Canva Connect `POST /v1/imports` accepts raw bytes, but needs the user's own OAuth integration.
4. Verify after import: `page_count` equals the lint slide count. `get-design-pages` thumbnails against a render of the source (the `pptx` skill's "Converting to Images" recipe). `get-design-content` text against the `pptx` skill's `scripts/slide_text.py`. Note any font Canva substituted.

## Canva to PPTX

1. Find the design id (`search-designs` or `get-design`). Call `get-export-formats` and confirm `pptx` is listed and which `page_numbers` it covers.
2. Call `export-design` with `format: pptx`. Check `job.status`. It can fail with `license_required` when the design has premium elements: tell the user, do not strip elements silently. Free plans export at standard quality.
3. Download `job.urls` immediately with `curl -fL` into a new directory.
4. Validate with the `pptx` skill: `scripts/office/validate.py out.pptx`, render to images, `scripts/slide_text.py`.
5. If an original `.pptx` exists: `python3 -I scripts/pptx_compat.py diff original.pptx out.pptx`. It lists slide count changes, words missing per slide, features lost per slide (transition, animation, chart, smartart, media, notes and so on), picture count drops, and fonts removed or added. Exit 1 means something was lost.
6. Add motion last. Canva says animations and embedded video do not carry into PPTX, and the `pptx` skill cannot author transitions or animations. Re-create them in PowerPoint after the final export.

## Authoring for Canva

- Keep text in real text boxes and shapes. Slides flattened to one picture import as one picture, not editable parts.
- Avoid charts, SmartArt, WordArt, 3D and pattern fills. Render a chart that matters as a picture or rebuild it as a table.
- Use one or two fonts. The lint lists the fonts the deck asks for. Compare with what Canva shows after import. If Canva substitutes, pick a font Canva has and rebuild. Do not assume a font list.
- Stay under Canva's reported import limits: 300 slides, 1,400 elements, 300 MB for `.pptx` (100 MB for `.ppt`).
- Do not rely on transitions or animations surviving any conversion.

## What to expect and how sure we are

| Item | PPTX to Canva | Canva to PPTX | Basis |
|---|---|---|---|
| Text, shapes, pictures | Imported as editable parts | Mostly kept and editable | Canva help snippets, unread in full |
| Fonts, line wrapping | May be substituted, wrapping can change | May need installing, wrapping can change | Canva help snippets |
| 3D objects, WordArt, pattern fills | May not import | n/a | Canva upload-requirements page text (localized copy) |
| Charts, SmartArt | Reported as unsupported | Unknown | Search summary of Canva help only |
| Transitions, animations | Not documented as imported, assume lost | Do not carry (Canva warns) | Canva help snippets |
| Video, audio | Unknown | Do not carry (Canva warns) | Canva help snippets |
| Speaker notes, masters, layouts | Unknown | Unknown | No source found |
| Size limit 300 MB `.pptx` | Stated | n/a | Canva page text |
| 300 slides, 1,400 elements | Reported | n/a | Search summary only |

Canva's help pages return HTTP 403 to automated fetches, so most rows come from search snippets. "Unknown" rows are answered by running `lint` then `diff` on a real deck, not by guessing.

## Companion skills

This skill does not build decks or author motion. If a step needs one of these and it is not installed, tell the user which to install instead of improvising.

- `pptx` (anthropics/skills, plugin `document-skills@anthropic-agent-skills`): required for creating, editing, validating and rendering `.pptx`.
- Canva connector: required for any Canva call.
- `animated-native-pptx` (wmzspace/claude-motion-skills, `tweenkit@claude-motion-skills`): optional, writes transitions and animations into `.pptx`. Use it only after the last Canva export.
- `claude-powerpoint-skill` (`building-powerpoint-decks@kalmstrom`): optional, guidance on when animation helps.

The last two are small third-party repositories that were read but not run. Review their scripts before use. Use one deck-building skill, not several.

## Known gaps

- The Canva MCP calls above follow canva.dev tool documentation (read 2026-11-27) and were not run: no Canva connector was configured where this skill was written. Confirm each tool's parameters from the live tool schema before the first call.
- The checker compares the **set** of words per slide, picture counts, per-slide feature flags and fonts. It does not compare layout, colour, order of words, or duplicates. Always compare rendered images too.
- Tested with unit tests (`python3 -I scripts/test_pptx_compat.py`), two real `.pptx` files, and a LibreOffice round trip as a stand-in. Never tested against a real Canva import or export.
