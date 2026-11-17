"""Thin wrapper delegating train.json evaluation to tools/eval_rules.py."""
import argparse
import sys
from pathlib import Path

_TOOLS_DIR = Path(__file__).resolve().parent / "tools"
if str(_TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOLS_DIR))

from _common import DEFAULT_TRAIN, build_train_index, load_json  # noqa: E402
from eval_rules import run  # noqa: E402
import src.transcriber as transcriber  # noqa: E402


def evaluate(input_path: str = str(DEFAULT_TRAIN)) -> None:
    """Print rules-only and with-lookup accuracy against train.json."""
    index = build_train_index(load_json(input_path))
    rules = transcriber.load_rules()
    total = len(index)
    rule_fails = run(index, rules, use_lookup=False)
    lookup_fails = run(index, rules, use_lookup=True)
    correct_rules = total - len(rule_fails)
    correct_lookup = total - len(lookup_fails)

    print(f"Total: {total}")
    print(f"Correct: {correct_lookup}")
    print(f"Accuracy: {correct_lookup / total * 100:.2f}%")
    print(f"Rules-only: {correct_rules}/{total} ({correct_rules / total * 100:.2f}%)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Evaluate transcription accuracy against training data."
    )
    parser.add_argument(
        "--input",
        default=str(DEFAULT_TRAIN),
        help="Path to training data (default: data/train.json)",
    )
    args = parser.parse_args()
    evaluate(args.input)
