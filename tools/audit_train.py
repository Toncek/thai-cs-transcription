#!/usr/bin/env python3
"""Audit data/train.json for broken Thai, swapped fields and phonetic conflicts.

Usage:
  python3 tools/audit_train.py                 # report only -> reports/train_audit.md
  python3 tools/audit_train.py --oov           # also flag words unknown to pythainlp dictionary
  python3 tools/audit_train.py --fix           # apply mechanical Thai cleanup (PUA, ํา, stray spaces)
  python3 tools/audit_train.py --fix-swaps     # swap cz<->czph / sk<->skph where clearly reversed
  python3 tools/audit_train.py --strict        # exit 1 if any ERROR remains (for CI)
"""
import argparse
import difflib
import re
from collections import defaultdict

from _common import (DEFAULT_TRAIN, REPORTS, build_train_index, clean_thai,
                     iter_train_words, load_json, save_json)

PUA = re.compile(r"[\ue000-\uf8ff]")
THAI = re.compile(r"[\u0e00-\u0e7f]")
TONE_BEFORE_VOWEL = re.compile(r"[่้๊๋][\u0e31\u0e34-\u0e39\u0e47]")
TONE_AFTER_AA = re.compile(r"า[่้๊๋]")
SPACE_BEFORE_MARK = re.compile(r"\s[\u0e31\u0e34-\u0e3a\u0e47-\u0e4e]")


def _rule_engine():
    import src.transcriber as t
    t._LOOKUP_CACHE = {}  # judge against pure rules, not memorised (possibly wrong) lookup
    rules = t.load_rules()
    return lambda th: t.transcribe(th, rules)


def _similar(a, b):
    return difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()


def check_word(w, rule_fn):
    issues = []
    th, czph, skph = w.get("th", ""), w.get("czph", ""), w.get("skph", "")
    cz = w.get("cz", "")
    for field in ("th", "cz", "sk", "czph", "skph"):
        if not str(w.get(field, "")).strip():
            issues.append(("ERROR", "EMPTY_FIELD", f"`{field}` is empty"))
    if PUA.search(th):
        issues.append(("ERROR", "PUA", "legacy font glyph (U+F7xx) instead of Thai tone mark"))
    if "\u0e4d" in th:
        issues.append(("ERROR", "DECOMPOSED_AM", "ํ + า used instead of ำ"))
    if SPACE_BEFORE_MARK.search(th):
        issues.append(("ERROR", "SPACE_BEFORE_MARK", "space before vowel/tone mark"))
    if TONE_BEFORE_VOWEL.search(th):
        issues.append(("WARN", "TONE_BEFORE_VOWEL", "tone mark typed before upper/lower vowel"))
    if TONE_AFTER_AA.search(th):
        issues.append(("WARN", "TONE_AFTER_AA", "tone mark after า (should sit on consonant)"))
    if THAI.search(czph) or THAI.search(skph):
        issues.append(("ERROR", "THAI_IN_PHONETIC", "Thai characters inside czph/skph"))
    if czph and skph and czph != skph:
        issues.append(("INFO", "CZPH_NE_SKPH", f"czph `{czph}` != skph `{skph}`"))
    if rule_fn and th and czph and cz and not THAI.search(cz):
        guess = rule_fn(th)
        if _similar(cz, guess) - _similar(czph, guess) > 0.25:
            issues.append(("ERROR", "SWAP_SUSPECT", f"cz `{cz}` looks like phonetics, czph `{czph}` like meaning"))
    return issues


def oov_checker():
    try:
        from pythainlp.corpus import thai_words
        from pythainlp.tokenize import word_tokenize
    except ImportError:
        print("pythainlp missing: --oov skipped (run `make venv`)")
        return None
    vocab = thai_words()

    def check(th):
        out = []
        for part in re.sub(r"[\s…/().!?0-9,\-ๆฯ]+", " ", th).split():
            out += [t for t in word_tokenize(part, engine="newmm") if t not in vocab and len(t) > 1]
        return out
    return check


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=str(DEFAULT_TRAIN))
    ap.add_argument("--report", default=str(REPORTS / "train_audit.md"))
    ap.add_argument("--oov", action="store_true", help="flag tokens unknown to the pythainlp dictionary")
    ap.add_argument("--fix", action="store_true", help="apply mechanical Thai cleanup and save")
    ap.add_argument("--fix-swaps", action="store_true", help="swap cz/czph and sk/skph on SWAP_SUSPECT entries")
    ap.add_argument("--no-swap-check", action="store_true", help="skip rule-engine based swap detection (faster)")
    ap.add_argument("--strict", action="store_true", help="exit 1 when ERRORs remain")
    args = ap.parse_args()

    data = load_json(args.input)
    rule_fn = None if args.no_swap_check else _rule_engine()
    oov = oov_checker() if args.oov else None

    fixed = swapped = 0
    rows = defaultdict(list)
    for ci, wi, w in iter_train_words(data):
        if args.fix:
            new_th = clean_thai(w.get("th", ""))
            if new_th != w.get("th"):
                w["th"] = new_th
                fixed += 1
        issues = check_word(w, rule_fn)
        if args.fix_swaps and any(code == "SWAP_SUSPECT" for _, code, _ in issues):
            w["cz"], w["czph"] = w["czph"], w["cz"]
            w["sk"], w["skph"] = w["skph"], w["sk"]
            swapped += 1
            issues = [i for i in issues if i[1] != "SWAP_SUSPECT"]
        if oov:
            unknown = oov(w.get("th", ""))
            if unknown:
                issues.append(("INFO", "OOV", f"unknown tokens {unknown} (typo or loanword?)"))
        title = data["chapters"][ci].get("title", "")
        for sev, code, msg in issues:
            rows[code].append((sev, f"{ci}:{wi}", title, w.get("th", ""), w.get("cz", ""), w.get("czph", ""), msg))

    index = build_train_index(data)
    for key, info in index.items():
        if len(info["variants"]) > 1:
            rows["CONFLICT"].append(("WARN", "-", "", info["th"], info["cz"], info["czph"],
                                     f"{info['count']}x with variants {info['variants']} -> using `{info['czph']}`"))

    if args.fix or args.fix_swaps:
        save_json(args.input, data)

    counts = {sev: sum(1 for r in rs for _ in [0] if r[0] == sev) for sev in ("ERROR", "WARN", "INFO") for rs in [sum(rows.values(), [])]}
    lines = ["# train.json audit", "",
             f"- Words: {sum(1 for _ in iter_train_words(data))}, unique Thai keys: {len(index)}",
             f"- ERROR: {counts['ERROR']}, WARN: {counts['WARN']}, INFO: {counts['INFO']}",
             f"- Fixed Thai this run: {fixed}, swapped entries this run: {swapped}", ""]
    for code in sorted(rows, key=lambda c: (["ERROR", "WARN", "INFO"].index(rows[c][0][0]), c)):
        lines += [f"## {code} ({len(rows[code])})", "", "| Sev | Pos | Chapter | th | cz | czph | Note |",
                  "|---|---|---|---|---|---|---|"]
        lines += [f"| {' | '.join(str(x).replace('|', '/') for x in r)} |" for r in rows[code]]
        lines.append("")
    REPORTS.mkdir(exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"ERROR={counts['ERROR']} WARN={counts['WARN']} INFO={counts['INFO']} fixed={fixed} swapped={swapped} -> {args.report}")
    if args.strict and counts["ERROR"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
