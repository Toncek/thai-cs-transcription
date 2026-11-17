"""Shared helpers for thai-cs-transcription maintenance scripts.

`data/train.json` is the single source of truth for `czph` / `skph`
(Czech / Slovak phonetic reading of Thai). Every tool here reads it
through these helpers so matching rules stay identical everywhere.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.transcriber import normalize_thai_text  # noqa: E402

DEFAULT_TRAIN = ROOT / "data" / "train.json"
DEFAULT_VOCAB_PRO = ROOT.parent / "thai-vocab-pro-smart-srs"
REPORTS = ROOT / "reports"

COMBINING_MARKS = "\u0e31\u0e34-\u0e3a\u0e47-\u0e4e"
SPACE_BEFORE_MARK = re.compile(rf"\s+([{COMBINING_MARKS}])")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def clean_thai(th: str) -> str:
    """Mechanical, meaning-preserving Thai cleanup (PUA, sara am, stray spaces)."""
    th = normalize_thai_text(th)
    th = SPACE_BEFORE_MARK.sub(r"\1", th)
    th = re.sub(r"\s{2,}", " ", th)
    return th.strip()


def norm_key(th: str) -> str:
    """Matching key: cleaned Thai without phinthu and without any whitespace."""
    return re.sub(r"\s+", "", clean_thai(th).replace("\u0e3a", ""))


def iter_train_words(data):
    for ci, ch in enumerate(data.get("chapters", [])):
        for wi, w in enumerate(ch.get("words", [])):
            yield ci, wi, w


def build_train_index(data):
    """key -> {czph, skph, th, cz, sk, variants, count}.

    When the same Thai word appears several times with different phonetics,
    the most frequent variant wins (ties -> first occurrence). Conflicts are
    exposed via `variants` so they can be reported, never silently hidden.
    """
    groups = {}
    for _, _, w in iter_train_words(data):
        if not w.get("th") or not w.get("czph"):
            continue
        groups.setdefault(norm_key(w["th"]), []).append(w)

    index = {}
    for key, entries in groups.items():
        counts = Counter(e["czph"].strip() for e in entries)
        best = max(counts, key=lambda v: (counts[v], -[e["czph"].strip() for e in entries].index(v)))
        first = next(e for e in entries if e["czph"].strip() == best)
        index[key] = {
            "czph": best,
            "skph": (first.get("skph") or best).strip(),
            "th": first["th"],
            "cz": first.get("cz", ""),
            "sk": first.get("sk", ""),
            "variants": sorted(counts),
            "count": len(entries),
        }
    return index
