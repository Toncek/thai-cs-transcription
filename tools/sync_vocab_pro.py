#!/usr/bin/env python3
"""Sync phonetic transcriptions from data/train.json to thai-vocab-pro-smart-srs chapters.

Dry run by default; pass --apply to write changed chapter files.
"""
import argparse
import difflib
from collections import defaultdict
from pathlib import Path

from _common import (DEFAULT_TRAIN, DEFAULT_VOCAB_PRO, REPORTS,
                     build_train_index, iter_train_words, load_json, norm_key,
                     save_json)

from src.transcriber import explain_word_structure, load_rules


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


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", default=str(DEFAULT_TRAIN), help="Path to train.json")
    ap.add_argument("--vocab-pro", default=str(DEFAULT_VOCAB_PRO), help="Path to thai-vocab-pro-smart-srs repo")
    ap.add_argument("--report", default=str(REPORTS / "vocab_pro_sync.md"), help="Markdown report path")
    ap.add_argument("--apply", action="store_true", help="Write updated chapter_*.json files")
    ap.add_argument("--meaning-match", action="store_true", help="Fallback to unique (cz, sk) pair matching")
    ap.add_argument("--fix-thai", action="store_true", help="Replace app th and regenerate syllables for meaning matches")
    ap.add_argument("--check", action="store_true", help="Exit 1 if any drift is detected")
    args = ap.parse_args()

    train_data = load_json(args.input)
    train_index = build_train_index(train_data)
    meaning_index = build_meaning_index(train_data, train_index) if args.meaning_match else {}
    rules = load_rules() if args.fix_thai else None

    chapters_dir = Path(args.vocab_pro) / "assets" / "chapters"
    chapter_files = sorted(chapters_dir.glob("chapter_*.json"))
    if not chapter_files:
        raise FileNotFoundError(f"No chapter_*.json files found in {chapters_dir}")

    total_words = exact = meaning = ph_changed = swaps = thai_fixed = files_changed = 0
    changes = []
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

        if file_dirty:
            files_changed += 1
            if args.apply:
                save_json(ch_path, ch_data)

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
        f"- Drift: ph_changed={ph_changed}, swaps={swaps}, thai_fixed={thai_fixed}, files_changed={files_changed}",
        f"- Train conflicts: {len(conflicts)}",
        "",
        f"## Changes ({len(changes)})",
        "",
        "| Chapter | ID | th | Match | Field | Old | New |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [f"| {' | '.join(_md_cell(c) for c in row)} |" for row in changes]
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

    print(
        f"exact={exact} meaning={meaning} unmatched={len(unmatched)} "
        f"ph_changed={ph_changed} swaps={swaps} thai_fixed={thai_fixed} "
        f"files_changed={files_changed} ({mode}) -> {args.report}"
    )
    if args.check and (ph_changed or swaps or thai_fixed):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
