#!/usr/bin/env python3
"""Evaluate the rule engine against train.json and write reports/eval.md.

Two scores are reported:
  * rules-only   – lookup.json disabled: measures real syntax/semantic coverage
  * with-lookup  – what the generators actually emit

Failures are categorised (whitespace-only, diacritics/length-only, other) so
it is clear which rule work gives the biggest win.

Usage:
  python3 tools/eval_rules.py [--top 80] [--word ครับ]
"""
import argparse
import unicodedata
from collections import Counter

from _common import DEFAULT_TRAIN, REPORTS, build_train_index, load_json

import src.transcriber as t


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def category(expected, got):
    if expected.replace(" ", "") == got.replace(" ", ""):
        return "whitespace"
    if strip_accents(expected).replace(" ", "") == strip_accents(got).replace(" ", ""):
        return "vowel-length/diacritics"
    return "other"


def run(index, rules, use_lookup):
    t._LOOKUP_CACHE = None if use_lookup else {}
    fails = []
    for info in index.values():
        got = t.transcribe(info["th"], rules)
        if got != info["czph"]:
            fails.append((info["th"], info["czph"], got, category(info["czph"], got)))
    t._LOOKUP_CACHE = None
    return fails


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", default=str(DEFAULT_TRAIN))
    ap.add_argument("--report", default=str(REPORTS / "eval.md"))
    ap.add_argument("--top", type=int, default=80, help="failures listed in report")
    ap.add_argument("--word", help="debug a single Thai word (prints syllable breakdown) and exit")
    args = ap.parse_args()

    rules = t.load_rules()
    if args.word:
        t._LOOKUP_CACHE = {}
        print("rules :", t.transcribe(args.word, rules))
        for s in t.explain_word_structure(args.word, rules):
            print("  ", s)
        return

    index = build_train_index(load_json(args.input))
    total = len(index)
    rule_fails = run(index, rules, use_lookup=False)
    lookup_fails = run(index, rules, use_lookup=True)
    cats = Counter(f[3] for f in rule_fails)

    pct = lambda n: f"{(total - n) / total * 100:.2f}%"
    lines = ["# Evaluation vs data/train.json", "",
             f"Unique Thai entries: {total}", "",
             "| Mode | Correct | Accuracy |", "|---|---|---|",
             f"| rules-only | {total - len(rule_fails)} | {pct(len(rule_fails))} |",
             f"| with-lookup | {total - len(lookup_fails)} | {pct(len(lookup_fails))} |", "",
             "## Rules-only failure categories", ""]
    lines += [f"- {k}: {v}" for k, v in cats.most_common()]
    lines += ["", f"## First {args.top} rules-only failures", "",
              "| th | expected | got | category |", "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in rule_fails[:args.top]]
    if lookup_fails:
        lines += ["", "## With-lookup failures (should be 0 after `make lookup`)", "",
                  "| th | expected | got |", "|---|---|---|"]
        lines += [f"| {a} | {b} | {c} |" for a, b, c, _ in lookup_fails]
    REPORTS.mkdir(exist_ok=True)
    with open(args.report, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"rules-only {pct(len(rule_fails))} | with-lookup {pct(len(lookup_fails))} | {dict(cats)} -> {args.report}")


if __name__ == "__main__":
    main()
