#!/usr/bin/env python3
"""Sync phonetic transcriptions from data/train.json and src/transcriber.py to thai-vocab-pro-smart-srs.

Dry run by default; pass --apply to write changed files.
"""
import argparse
import difflib
import json
import re
from collections import defaultdict
from pathlib import Path

from _common import (DEFAULT_TRAIN, DEFAULT_VOCAB_PRO, REPORTS,
                     build_train_index, iter_train_words, load_json, norm_key,
                     save_json)

from src.transcriber import (explain_word_structure, load_lookup, load_rules,
                             transcribe)


def _md_cell(val) -> str:
    return str(val).replace("|", "/").replace("\n", " ")


def build_meaning_index(data, train_index):
    """Map unique (cz.lower(), sk.lower()) pairs to their train_index entry."""
    by_pair = defaultdict(set)
    for _, _, w in iter_train_words(data):
        th = w.get("th", "")
        czph = w.get("czph", "")
        cz = (w.get("cz") or "").strip().lower()
        sk = (w.get("sk") or "").strip().lower()
        if th and czph and cz and sk:
            by_pair[(cz, sk)].add(norm_key(th))

    meaning_index = {}
    for pair, keys in by_pair.items():
        if len(keys) == 1:
            key = next(iter(keys))
            if key in train_index:
                meaning_index[pair] = train_index[key]
    return meaning_index


_DART_CALL_RE = re.compile(r"CuratedDialogue(Turn|Choice)\((?!\{)")
_DART_FIELD_RE = re.compile(
    r"^([ \t]*(th|czph|skph):\s*)(['\"])((?:\\.|(?!\3)[^\\\n])*)\3(\s*,)",
    re.MULTILINE,
)

_DART_UNESCAPE = {
    "\\": "\\",
    "'": "'",
    '"': '"',
    "$": "$",
    "n": "\n",
    "r": "\r",
    "t": "\t",
}


def _unescape_dart_string(raw: str) -> str:
    """Decode common Dart single-line string escape sequences."""
    out = []
    i = 0
    while i < len(raw):
        if raw[i] == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            out.append(_DART_UNESCAPE.get(nxt, nxt))
            i += 2
        else:
            out.append(raw[i])
            i += 1
    return "".join(out)


def _escape_dart_string(value: str, quote: str) -> str:
    """Encode a Python string for a Dart single-line string literal."""
    escaped = (
        value.replace("\\", "\\\\")
        .replace("$", "\\$")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return escaped.replace(quote, f"\\{quote}")


def _sync_ph_fields(item: dict, th_key: str, rules) -> list:
    """Update czph/skph on a JSON dict from its Thai field via transcribe()."""
    th = (item.get(th_key) or "").strip()
    if not th:
        return []
    targets = {
        "czph": transcribe(th, rules, lang="cz"),
        "skph": transcribe(th, rules, lang="sk"),
    }
    diffs = []
    for field, target in targets.items():
        old = item.get(field, "")
        if old != target:
            diffs.append((field, old, target))
            item[field] = target
    return diffs


def _iter_dart_dialogue_blocks(text: str):
    """Yield (kind, start_idx, end_idx) for CuratedDialogueTurn/Choice calls."""
    for m in _DART_CALL_RE.finditer(text):
        kind = m.group(1)
        idx = m.end()
        depth = 1
        in_quote = None
        while idx < len(text) and depth > 0:
            ch = text[idx]
            if in_quote:
                if ch == "\\":
                    idx += 2
                    continue
                if ch == in_quote:
                    in_quote = None
            else:
                if ch in ("'", '"'):
                    in_quote = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            idx += 1
        if depth == 0:
            yield kind, m.start(), idx


def sync_story_curriculum(story_path: Path, rules, apply: bool) -> dict:
    """Validate and optionally update czph/skph in story_curriculum.json."""
    if not story_path.exists():
        raise FileNotFoundError(f"story_curriculum.json not found at {story_path}")

    raw_text = story_path.read_text(encoding="utf-8")
    had_trailing_nl = raw_text.endswith("\n")
    story_data = load_json(story_path)

    counts = {
        "dialogueLines": {"total": 0, "changed": 0},
        "choices": {"total": 0, "changed": 0},
    }
    changes = []
    dirty = False

    for section in ("dialogueLines", "choices"):
        for item in story_data.get(section, []):
            counts[section]["total"] += 1
            item_id = item.get("id", "")
            th = item.get("thai", "")
            diffs = _sync_ph_fields(item, "thai", rules)
            if diffs:
                counts[section]["changed"] += 1
                dirty = True
                for field, old, new in diffs:
                    changes.append((section, item_id, th, field, old, new))

    if dirty and apply:
        if had_trailing_nl:
            save_json(story_path, story_data)
        else:
            with open(story_path, "w", encoding="utf-8") as f:
                json.dump(story_data, f, ensure_ascii=False, indent=2)

    return {
        "counts": counts,
        "changes": changes,
        "dirty": dirty,
    }


def sync_dart_dialogues(dart_path: Path, rules, apply: bool) -> dict:
    """Validate and optionally update czph/skph in curated_situational_dialogues.dart."""
    if not dart_path.exists():
        raise FileNotFoundError(f"curated_situational_dialogues.dart not found at {dart_path}")

    text = dart_path.read_text(encoding="utf-8")
    turns_total = turns_changed = choices_total = choices_changed = 0
    changes = []
    edits = []

    for kind, start, end in _iter_dart_dialogue_blocks(text):
        if kind == "Turn":
            turns_total += 1
        else:
            choices_total += 1

        block = text[start:end]
        fields = {}
        for fm in _DART_FIELD_RE.finditer(block):
            fields[fm.group(2)] = {
                "quote": fm.group(3),
                "raw": fm.group(4),
                "val": _unescape_dart_string(fm.group(4)),
                "val_start": start + fm.start(4),
                "val_end": start + fm.end(4),
                "line": text.count("\n", 0, start + fm.start(2)) + 1,
            }

        th_info = fields.get("th")
        if not th_info or not th_info["val"].strip():
            continue

        th = th_info["val"].strip()
        targets = {
            "czph": transcribe(th, rules, lang="cz"),
            "skph": transcribe(th, rules, lang="sk"),
        }

        block_dirty = False
        for field_name in ("czph", "skph"):
            f_info = fields.get(field_name)
            if not f_info:
                continue
            target = targets[field_name]
            if f_info["val"] != target:
                block_dirty = True
                escaped = _escape_dart_string(target, f_info["quote"])
                edits.append((f_info["val_start"], f_info["val_end"], escaped))
                changes.append(
                    (f"L{f_info['line']}", kind, th, field_name, f_info["val"], target)
                )

        if block_dirty:
            if kind == "Turn":
                turns_changed += 1
            else:
                choices_changed += 1

    dirty = bool(edits)
    if dirty and apply:
        parts = []
        cursor = 0
        for s_idx, e_idx, replacement in sorted(edits):
            parts.append(text[cursor:s_idx])
            parts.append(replacement)
            cursor = e_idx
        parts.append(text[cursor:])
        dart_path.write_text("".join(parts), encoding="utf-8")

    return {
        "turns_total": turns_total,
        "turns_changed": turns_changed,
        "choices_total": choices_total,
        "choices_changed": choices_changed,
        "changes": changes,
        "dirty": dirty,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default=str(DEFAULT_TRAIN), help="Path to train.json")
    ap.add_argument("--vocab-pro", default=str(DEFAULT_VOCAB_PRO), help="Path to thai-vocab-pro-smart-srs repo")
    ap.add_argument("--report", default=str(REPORTS / "vocab_pro_sync.md"), help="Markdown report path")
    ap.add_argument("--apply", action="store_true", help="Write updated files")
    ap.add_argument("--meaning-match", action="store_true", help="Fallback to unique (cz, sk) pair matching")
    ap.add_argument("--fix-thai", action="store_true", help="Replace app th and regenerate syllables for meaning matches")
    ap.add_argument("--sentences", action="store_true", help="Also sync chapter sentences[] via transcriber")
    ap.add_argument("--stories", action="store_true", help="Also sync story_curriculum.json via transcriber")
    ap.add_argument("--dialogues", action="store_true", help="Also sync curated_situational_dialogues.dart via transcriber")
    ap.add_argument("--all-content", action="store_true", help="Enable --sentences, --stories, and --dialogues")
    ap.add_argument("--check", action="store_true", help="Exit 1 if any drift is detected")
    args = ap.parse_args()

    do_sentences = args.all_content or args.sentences
    do_stories = args.all_content or args.stories
    do_dialogues = args.all_content or args.dialogues

    train_data = load_json(args.input)
    train_index = build_train_index(train_data)
    meaning_index = build_meaning_index(train_data, train_index) if args.meaning_match else {}
    rules = None
    if args.fix_thai or do_sentences or do_stories or do_dialogues:
        rules = load_rules()
        load_lookup()

    vocab_pro_root = Path(args.vocab_pro)
    chapters_dir = vocab_pro_root / "assets" / "chapters"
    chapter_files = sorted(chapters_dir.glob("chapter_*.json"))
    if not chapter_files:
        raise FileNotFoundError(f"No chapter_*.json files found in {chapters_dir}")

    total_words = exact = meaning = ph_changed = swaps = thai_fixed = files_changed = 0
    total_sentences = sent_changed = 0
    changes = []
    sentence_changes = []
    unmatched = []
    skipped_meaning = []

    for ch_path in chapter_files:
        ch_data = load_json(ch_path)
        ch_name = ch_path.name
        file_dirty = False

        for w in ch_data.get("words", []):
            total_words += 1
            wid = w.get("id", "")
            th = w.get("th", "")
            key = norm_key(th)

            if key in train_index:
                t = train_index[key]
                match_kind = "exact"
                exact += 1
            elif args.meaning_match:
                pair = ((w.get("cz") or "").strip().lower(), (w.get("sk") or "").strip().lower())
                if pair in meaning_index:
                    t = meaning_index[pair]
                    t_key = norm_key(t["th"])
                    same_ph = (w.get("czph") or "").strip() == t["czph"]
                    near_th = (
                        len(key) == len(t_key)
                        and difflib.SequenceMatcher(None, key, t_key).ratio() >= 0.80
                    )
                    if same_ph or near_th:
                        match_kind = "meaning"
                        meaning += 1
                    else:
                        skipped_meaning.append(
                            (ch_name, wid, th, t["th"], w.get("cz", ""), w.get("czph", ""), t["czph"])
                        )
                        unmatched.append((ch_name, wid, th, w.get("cz", ""), w.get("czph", "")))
                        continue
                else:
                    unmatched.append((ch_name, wid, th, w.get("cz", ""), w.get("czph", "")))
                    continue
            else:
                unmatched.append((ch_name, wid, th, w.get("cz", ""), w.get("czph", "")))
                continue

            app_cz = (w.get("cz") or "").strip()
            app_czph = (w.get("czph") or "").strip()
            if app_cz == t["czph"] and app_czph == t["cz"].strip():
                swaps += 1
                if w.get("cz") != t["cz"]:
                    changes.append((ch_name, wid, th, match_kind, "cz (swap)", w.get("cz", ""), t["cz"]))
                    w["cz"] = t["cz"]
                    file_dirty = True
                if w.get("sk") != t["sk"]:
                    changes.append((ch_name, wid, th, match_kind, "sk (swap)", w.get("sk", ""), t["sk"]))
                    w["sk"] = t["sk"]
                    file_dirty = True

            word_ph_changed = False
            if w.get("czph") != t["czph"]:
                changes.append((ch_name, wid, th, match_kind, "czph", w.get("czph", ""), t["czph"]))
                w["czph"] = t["czph"]
                file_dirty = True
                word_ph_changed = True
            if w.get("skph") != t["skph"]:
                changes.append((ch_name, wid, th, match_kind, "skph", w.get("skph", ""), t["skph"]))
                w["skph"] = t["skph"]
                file_dirty = True
                word_ph_changed = True
            if word_ph_changed:
                ph_changed += 1

            if args.fix_thai and match_kind == "meaning" and w.get("th") != t["th"]:
                changes.append((ch_name, wid, th, match_kind, "th+syllables", th, t["th"]))
                w["th"] = t["th"]
                w["syllables"] = explain_word_structure(t["th"], rules)
                thai_fixed += 1
                file_dirty = True

        if do_sentences:
            for s in ch_data.get("sentences", []):
                total_sentences += 1
                sid = s.get("id", "")
                th = s.get("th", "")
                diffs = _sync_ph_fields(s, "th", rules)
                if diffs:
                    sent_changed += 1
                    file_dirty = True
                    for field, old, new in diffs:
                        sentence_changes.append((ch_name, sid, th, field, old, new))

        if file_dirty:
            files_changed += 1
            if args.apply:
                save_json(ch_path, ch_data)

    story_res = None
    if do_stories:
        story_res = sync_story_curriculum(
            vocab_pro_root / "assets" / "story_curriculum.json", rules, args.apply
        )
        if story_res["dirty"]:
            files_changed += 1

    dialogue_res = None
    if do_dialogues:
        dialogue_res = sync_dart_dialogues(
            vocab_pro_root / "lib" / "data" / "curated_situational_dialogues.dart",
            rules,
            args.apply,
        )
        if dialogue_res["dirty"]:
            files_changed += 1

    conflicts = [
        (info["th"], info["czph"], ", ".join(info["variants"]), info["count"])
        for info in train_index.values()
        if len(info["variants"]) > 1
    ]

    mode = "apply" if args.apply else "dry-run"
    lines = [
        "# vocab_pro sync report",
        "",
        f"- Mode: {mode}",
        f"- Chapters scanned: {len(chapter_files)}, words: {total_words}",
        f"- Exact matches: {exact}, meaning matches: {meaning}, skipped meaning: {len(skipped_meaning)}, unmatched: {len(unmatched)}",
        f"- Word drift: ph_changed={ph_changed}, swaps={swaps}, thai_fixed={thai_fixed}",
        f"- Files changed (total): {files_changed}",
        f"- Train conflicts: {len(conflicts)}",
    ]

    if do_sentences:
        lines.append(f"- Chapter sentences scanned: {total_sentences}, changed: {sent_changed} (field edits: {len(sentence_changes)})")
    if story_res is not None:
        sc = story_res["counts"]
        lines.append(
            f"- Story curriculum: dialogueLines={sc['dialogueLines']['total']} (changed={sc['dialogueLines']['changed']}), "
            f"choices={sc['choices']['total']} (changed={sc['choices']['changed']}, field edits: {len(story_res['changes'])})"
        )
    if dialogue_res is not None:
        lines.append(
            f"- Dart dialogues: turns={dialogue_res['turns_total']} (changed={dialogue_res['turns_changed']}), "
            f"choices={dialogue_res['choices_total']} (changed={dialogue_res['choices_changed']}, field edits: {len(dialogue_res['changes'])})"
        )

    lines += [
        "",
        f"## Word Changes ({len(changes)})",
        "",
        "| Chapter | ID | th | Match | Field | Old | New |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in changes]

    if do_sentences:
        lines += [
            "",
            f"## Sentence Changes ({len(sentence_changes)})",
            "",
            "| Chapter | ID | th | Field | Old | New |",
            "|---|---|---|---|---|---|",
        ]
        lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in sentence_changes]

    if story_res is not None:
        lines += [
            "",
            f"## Story Curriculum Changes ({len(story_res['changes'])})",
            "",
            "| Section | ID | thai | Field | Old | New |",
            "|---|---|---|---|---|---|",
        ]
        lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in story_res["changes"]]

    if dialogue_res is not None:
        lines += [
            "",
            f"## Dart Dialogue Changes ({len(dialogue_res['changes'])})",
            "",
            "| Line | Kind | th | Field | Old | New |",
            "|---|---|---|---|---|---|",
        ]
        lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in dialogue_res["changes"]]

    lines += [
        "",
        f"## Skipped meaning matches ({len(skipped_meaning)})",
        "",
        "| Chapter | ID | app th | train th | cz | app czph | train czph |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in skipped_meaning]
    lines += [
        "",
        f"## Unmatched words ({len(unmatched)})",
        "",
        "| Chapter | ID | th | cz | czph |",
        "|---|---|---|---|---|",
    ]
    lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in unmatched]
    lines += [
        "",
        f"## Train conflicts ({len(conflicts)})",
        "",
        "| th | Chosen czph | Variants | Count |",
        "|---|---|---|---|",
    ]
    lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in conflicts]

    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    summary = (
        f"exact={exact} meaning={meaning} unmatched={len(unmatched)} "
        f"ph_changed={ph_changed} swaps={swaps} thai_fixed={thai_fixed}"
    )
    if do_sentences:
        summary += f" sentences_changed={sent_changed}/{total_sentences}"
    if story_res is not None:
        sc = story_res["counts"]
        story_changed = sc["dialogueLines"]["changed"] + sc["choices"]["changed"]
        story_total = sc["dialogueLines"]["total"] + sc["choices"]["total"]
        summary += f" story_changed={story_changed}/{story_total}"
    if dialogue_res is not None:
        dlg_changed = dialogue_res["turns_changed"] + dialogue_res["choices_changed"]
        dlg_total = dialogue_res["turns_total"] + dialogue_res["choices_total"]
        summary += f" dialogues_changed={dlg_changed}/{dlg_total}"
    summary += f" files_changed={files_changed} ({mode}) -> {args.report}"
    print(summary)

    has_drift = bool(
        ph_changed
        or swaps
        or thai_fixed
        or sent_changed
        or (story_res and story_res["dirty"])
        or (dialogue_res and dialogue_res["dirty"])
    )
    if args.check and has_drift:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
