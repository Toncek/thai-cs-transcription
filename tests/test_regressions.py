import json
from pathlib import Path
import pytest
from src.transcriber import transcribe, load_rules, parse_syllables
import src.transcriber


@pytest.fixture(autouse=True)
def _restore_lookup_cache():
    yield
    src.transcriber._LOOKUP_CACHE = None

def test_regression_cases():
    rules = load_rules()
    src.transcriber._LOOKUP_CACHE = {}  # force rule engine

    bad_cases_path = Path(__file__).parent / "regression_bad_cases.json"
    with open(bad_cases_path, "r", encoding="utf-8") as f:
        cases = json.load(f)

    expected_outputs = {
        "เล็ก": "lek",
        "เป็น": "pen",
        "เห็น": "hen",
        "หิว": "hyu",
        "ใหญ่": "jaj",
        "ใหม่": "maj",
        "อะไร": "a raj",
        "เก่า": "kau",
        "เอา": "au",
        "เงิน": "ngén",
        "อร่อย": "arój",
        "อย่างไร": "jáng raj",
        "อ่าน": "án",
        "ที่นั่น": "thý nan",
        "ระบบ": "rabob",
        "เสีย": "síja",
        "ไทย": "thaj",
        "คือ": "khú",
        "ทำให้": "tham haj",
        "กฎหมาย": "kot máj",
        "ทำงาน": "tham ngán",
        "เดือนพฦษภาคม": "dúan phrútsaphákhom"
    }

    for case in cases:
        thai = case["thai"]
        out = transcribe(thai, rules)
        assert out == expected_outputs[thai], f"Regression failed for {thai}: got {out}, expected {expected_outputs[thai]}"

def test_multiword_transcription():
    rules = load_rules()
    src.transcriber._LOOKUP_CACHE = {}  # force rule engine

    cases = {
        "วันนี้": "van ný",
        "วันนี้วันจันทร์": "van ný van džan",
        "เจอกันตอนบ่าย": "džé kan tón báj",
        "สวัสดีครับ": "savatdý khrap",
        "สามชั่วโมง": "sám čúa móng"
    }

    for thai, expected in cases.items():
        out = transcribe(thai, rules)
        assert " " in out, f"Multiword failed, expected space in {thai}: got {out}"
        assert out == expected, f"Expected {expected}, got {out}"

def test_rare_and_pua_characters():
    rules = load_rules()
    assert transcribe('ปฺน', rules) == 'pín'
    assert transcribe('หม้อหุงข้าวไฟฟา', rules) == 'mó hung kháu fajfá'
    assert transcribe('กระปอง', rules) == 'krapóng'

def test_special_chars():
    rules = load_rules()
    src.transcriber._LOOKUP_CACHE = {}

    # Tests that parentheses, brackets, and Latin letters passthrough without ?
    out = transcribe("A(ทดสอบ)[x]/…", rules)
    assert "?" not in out, f"Expected no '?' in output, got: {out}"


def test_karant_parsing():
    rules = load_rules()
    src.transcriber._LOOKUP_CACHE = {}

    assert parse_syllables("จันทร์") == ["จัน", "ทร์"]
    assert parse_syllables("เสิร์ฟ") == ["เสิ", "ร์", "ฟ"]
    assert parse_syllables("รถยนต์") == ["รถ", "ยน", "ต์"]
    assert transcribe("จันทร์", rules) == "džan"
    assert transcribe("เสิร์ฟ", rules) == "sép"
    assert transcribe("รถยนต์", rules) == "rot jon"


def test_resolve_segment_ph_for_sentence_tiles():
    from pathlib import Path
    import sys

    tools_dir = str(Path(__file__).resolve().parent.parent / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    from sync_vocab_pro import _resolve_segment_ph  # noqa: E402

    rules = load_rules()
    train_index = {
        "สวัสดี": {"th": "สวัสดี", "czph": "savat dý", "skph": "savat dý"},
    }
    vocab_index = {
        "ตลาด": ("ta lát", "ta lát"),
    }

    assert _resolve_segment_ph("สวัสดี", train_index, vocab_index, rules) == (
        "savat dý",
        "savat dý",
    )
    assert _resolve_segment_ph("ตลาด", train_index, vocab_index, rules) == (
        "ta lát",
        "ta lát",
    )
    czph, skph = _resolve_segment_ph("กินข้าว", train_index, vocab_index, rules)
    assert czph and skph
    assert not any("\u0e00" <= ch <= "\u0e7f" for ch in czph + skph)
    assert "?" not in czph and "?" not in skph
