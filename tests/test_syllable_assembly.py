"""Constructive syllable-assembly round-trip, parser/transcriber, and Cz/Sk tests."""
import json
import re
from pathlib import Path
import pytest

import src.transcriber as transcriber_mod
from src.transcriber import (
    explain_word_structure,
    load_rules,
    parse_syllables,
    transcribe,
)

TRAIN_PATH = Path(__file__).resolve().parent.parent / "data" / "train.json"
VOCAB_PRO_CHAPTERS_DIR = (
    Path(__file__).resolve().parent.parent.parent
    / "thai-vocab-pro-smart-srs"
    / "assets"
    / "chapters"
)
_THAI_CHAR_RE = re.compile(r"[\u0E01-\u0E4E]")
_SLOT_CHAR_RE = re.compile(r"^([^\s(]+)")
_EXEMPT_RAW = {"ๆ", "ฯ", "ใ"}


@pytest.fixture(autouse=True)
def _restore_lookup_cache():
    yield
    transcriber_mod._LOOKUP_CACHE = None


def _extract_slot_char(field_value: str) -> str:
    """Mirror SyllableBreakdown._extractChar() from the Flutter app."""
    if not field_value or field_value.startswith("(implicit"):
        return ""
    match = _SLOT_CHAR_RE.match(field_value)
    return match.group(1) if match else field_value


def assemble_syllable_from_slots(
    initial: str = "",
    vowel: str = "",
    tone: str = "",
    final_consonant: str = "",
) -> str:
    """Mirror SyllableLegoGame.assembleSyllableFromSlots() in Python."""
    init = (initial or "").strip()
    raw_vowel = (
        (vowel or "")
        .replace("-", "")
        .replace("\u0E4D\u0E32", "\u0E33")
        .strip()
    )
    tone_mark = (tone or "").strip()
    fin = (final_consonant or "").strip()

    if not init and not raw_vowel and not tone_mark and not fin:
        return ""

    if not init and not raw_vowel and not tone_mark and fin:
        return fin

    base_initial = init if init else "อ"
    leading = ""
    combining = ""
    trailing = ""

    for ch in raw_vowel:
        if ch in "เแโใไ" and not combining and not trailing:
            leading += ch
        elif ch in "\u0E31\u0E34\u0E35\u0E36\u0E37\u0E38\u0E39\u0E3A\u0E47\u0E4D":
            combining += ch
        else:
            trailing += ch

    if tone_mark == "์" or "์" in tone_mark:
        return f"{leading}{base_initial}{combining}{trailing}{fin}{tone_mark}"
    return f"{leading}{base_initial}{combining}{tone_mark}{trailing}{fin}"


def _assert_word_syllables_round_trip(th: str, rules: dict) -> int:
    """Explain word structure and assert every Thai syllable reassembles from slots."""
    checked = 0
    for syl in explain_word_structure(th, rules):
        raw = syl["raw_syllable"].replace("\u0E4D\u0E32", "\u0E33")
        if not _THAI_CHAR_RE.search(raw) or raw in _EXEMPT_RAW:
            continue
        assembled = assemble_syllable_from_slots(
            initial=_extract_slot_char(syl["initial_consonant"]),
            vowel=_extract_slot_char(syl["vowel_pattern"]),
            tone=syl["tone_mark"],
            final_consonant=_extract_slot_char(syl["final_consonant"]),
        ).replace("\u0E4D\u0E32", "\u0E33")
        assert assembled == raw, (
            f"Slot reconstruction mismatch for {th!r}: "
            f"got {assembled!r}, expected {raw!r}, slots={syl}"
        )
        checked += 1
    return checked


def test_train_syllable_assembly_round_trip():
    """Every Thai syllable in data/train.json reconstructs from its explained slots."""
    rules = load_rules()
    with open(TRAIN_PATH, "r", encoding="utf-8") as f:
        train_data = json.load(f)

    checked = 0
    for chapter in train_data.get("chapters", []):
        for word in chapter.get("words", []):
            th = word.get("th", "")
            if not th:
                continue
            checked += _assert_word_syllables_round_trip(th, rules)

    assert checked > 0


def test_vocab_pro_chapters_syllable_assembly_round_trip():
    """Every Thai syllable in thai-vocab-pro-smart-srs chapters reconstructs from slots."""
    if not VOCAB_PRO_CHAPTERS_DIR.is_dir():
        pytest.skip("Sibling thai-vocab-pro-smart-srs repository not present")

    chapter_files = sorted(VOCAB_PRO_CHAPTERS_DIR.glob("chapter_*.json"))
    assert chapter_files, f"No chapter_*.json files found in {VOCAB_PRO_CHAPTERS_DIR}"

    rules = load_rules()
    checked = 0
    words_checked = 0
    for chapter_file in chapter_files:
        with open(chapter_file, "r", encoding="utf-8") as f:
            chapter_data = json.load(f)
        for word in chapter_data.get("words", []):
            th = word.get("th", "")
            if not th:
                continue
            words_checked += 1
            checked += _assert_word_syllables_round_trip(th, rules)

    assert words_checked > 0
    assert checked > 0


@pytest.mark.parametrize(
    ("thai", "expected_syllables", "expected_phonetic"),
    [
        ("เสิร์ฟ", ["เสิ", "ร์", "ฟ"], "sép"),
        ("สัตว์", ["สัต", "ว์"], "sat"),
        ("ศัพท์", ["ศัพ", "ท์"], "sap"),
        ("แฮนด์", ["แฮน", "ด์"], "hén"),
        ("รัมย์", ["รัม", "ย์"], "ram"),
        ("หึงหวง", ["หึง", "หวง"], "hung huang"),
        ("ผลบวก", ["ผล", "บวก"], "phon búak"),
        ("สรรพนาม", ["สร", "รพ", "นาม"], "sap phanám"),
        ("ธรรมชาติ", ["ธร", "รม", "ชา", "ติ"], "thammačát"),
        ("กระทรวง", ["กระ", "ทรวง"], "krasuang"),
    ],
)
def test_karant_ro_han_and_compound_syllables(
    thai, expected_syllables, expected_phonetic
):
    rules = load_rules()
    transcriber_mod._LOOKUP_CACHE = {}
    assert parse_syllables(thai) == expected_syllables
    assert transcribe(thai, rules) == expected_phonetic


@pytest.mark.parametrize(
    ("thai", "expected_cz", "expected_sk"),
    [
        ("ลิง", "ling", "lyng"),
        ("เลีย", "líja", "lýja"),
    ],
)
def test_cz_vs_sk_hard_l_distinction(thai, expected_cz, expected_sk):
    rules = load_rules()
    assert transcribe(thai, rules, lang="cz") == expected_cz
    assert transcribe(thai, rules, lang="sk") == expected_sk
