#!/usr/bin/env python3
"""Build src/lookup.json from data/train.json for entries where pure rules fail."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))

from _common import DEFAULT_TRAIN, build_train_index, load_json, save_json  # noqa: E402
import src.transcriber as t  # noqa: E402


def build_lookup(input_path, output_path, fresh=False):
    data = load_json(input_path)
    index = build_train_index(data)
    rules = t.load_rules()

    # Pass 1: pure rules (empty lookup cache)
    t._LOOKUP_CACHE = {}

    exceptions = {}
    for info in index.values():
        th = info["th"]
        expected = info["czph"]
        try:
            got = t.transcribe(th, rules)
            if got != expected:
                exceptions[th] = expected
        except Exception:
            exceptions[th] = expected

    out = Path(output_path)
    if not fresh and out.exists():
        lookup = load_json(out)
        lookup.update(exceptions)
    else:
        lookup = dict(exceptions)

    # Pass 2: evaluate WITH the newly built lookup active so multi-word entries whose pure-rule output
    # passed (e.g. หมายถึง) are also captured if sub-token lookup hits cause a mismatch at runtime.
    extra = 0
    for _ in range(3):
        t._LOOKUP_CACHE = dict(lookup)
        added_this_round = 0
        for info in index.values():
            th = info["th"]
            expected = info["czph"]
            try:
                got = t.transcribe(th, rules)
            except Exception:
                got = None
            if got != expected:
                lookup[th] = expected
                added_this_round += 1
        extra += added_this_round
        if added_this_round == 0:
            break

    t._LOOKUP_CACHE = None

    sorted_lookup = dict(sorted(lookup.items()))
    save_json(out, sorted_lookup)
    print(f"Found {len(exceptions)} pure-rule failures (+{extra} with-lookup fixes); saved {len(sorted_lookup)} entries to {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build an exception dictionary (lookup.json) from training data.")
    parser.add_argument("--input", default=str(DEFAULT_TRAIN), help="Path to training data (default: data/train.json)")
    parser.add_argument("--output", default=str(ROOT / "src" / "lookup.json"), help="Path to output lookup dictionary (default: src/lookup.json)")
    parser.add_argument("--fresh", action="store_true", help="Rebuild lookup from scratch instead of merging into existing")
    args = parser.parse_args()

    build_lookup(args.input, args.output, fresh=args.fresh)
