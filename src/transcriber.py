import json
import logging
import re
from pathlib import Path

try:
    from pythainlp.tokenize import subword_tokenize
except ImportError:
    subword_tokenize = None

logger = logging.getLogger(__name__)

LEADING_VOWELS = set("เแโใไ")
FOLLOWING_VOWELS = set("าิีึืุู็ัำํะ")
COMBINING_VOWELS = set("ัิีึืุู็ํ")
TONE_MARKS = set("่้๊๋")
SILENT_MARK = "์"
PHINTHU = "ฺ"

CONSONANTS = set(chr(i) for i in range(ord('ก'), ord('ฮ') + 1))

ALLOWED_CHARS = set(
    "abcdefghijklmnopqrstuvwxyzáéíóúüůřěščžö"
    "ABCDEFGHIJKLMNOPQRSTUVWXYZÁÉÍÓÚÜŮŘĚŠČŽÖ"
    "0123456789 -.,()[]/…?!:;\"'‘’“”„฿"
)

TRUE_CLUSTERS = {
    "กร", "กล", "กว",
    "ขร", "ขล", "ขว",
    "คร", "คล", "คว",
    "ตร",
    "ปร", "ปล",
    "ผร", "ผล",
    "พร", "พล",
    "บร", "บล",
    "ฟร", "ฟล",
    "ดร",
}

# False clusters where ทร sounds like s (handled contextually)
FALSE_S_TR_STEMS = ("ทราย", "ทรง", "ทราบ", "ทรัพ", "ทรวง", "ไทร", "ทรุด", "โทรม", "อินทรี", "พุทรา", "มัทรี")
SILENT_R_CLUSTERS = {"ศร", "สร", "จร", "ซร"}
HO_NAM_SONORANTS = set("งญนมยรลว")

PUA_MAP = {
    "\uf705": "่",
    "\uf706": "้",
    "\uf707": "๊",
    "\uf708": "๋",
    "\uf709": "์",
    "\uf70a": "๋",
    "\uf70b": "่",
    "\uf70c": "้",
    "\uf70d": "๊",
    "\uf70e": "๋",
    "\uf70f": "์",
    "\uf710": "ั",
    "\uf711": "ิ",
    "\uf712": "ี",
    "\uf713": "ึ",
    "\uf714": "ื",
    "\uf718": "ุ",
    "\uf719": "ู",
    "\uf71a": "ฺ",
}

# Vowels after which a final consonant cannot normally appear (except silent karant)
OPEN_ONLY_VOWELS = set("ใไำะ")


def load_rules(rules_path=None):
    if rules_path is None:
        rules_path = Path(__file__).parent.parent / "spec" / "rules.json"
    with open(rules_path, "r", encoding="utf-8") as f:
        return json.load(f)


_LOOKUP_CACHE = None


def load_lookup(lookup_path=None):
    global _LOOKUP_CACHE
    if _LOOKUP_CACHE is not None:
        return _LOOKUP_CACHE
    if lookup_path is None:
        lookup_path = Path(__file__).parent / "lookup.json"
    if not lookup_path.exists():
        _LOOKUP_CACHE = {}
        return _LOOKUP_CACHE
    with open(lookup_path, "r", encoding="utf-8") as f:
        _LOOKUP_CACHE = json.load(f)
    return _LOOKUP_CACHE


def normalize_thai_text(text: str) -> str:
    """Normalize legacy PUA glyphs and decomposed sara-am into standard Unicode Thai."""
    for pua, std in PUA_MAP.items():
        if pua in text:
            text = text.replace(pua, std)
    # Decomposed sara am: nikhahit (\u0e4d) + optional tone + sara aa (\u0e32)
    text = re.sub(r"\u0e4d([่้๊๋]?)\u0e32", r"\1ำ", text)
    text = re.sub(r"([่้๊๋])\u0e4d\u0e32", r"\1ำ", text)
    return text


def _log_unknown(char):
    unknown_path = Path(__file__).parent.parent / "reports" / "unknown_chars.md"
    unknown_path.parent.mkdir(parents=True, exist_ok=True)

    if not unknown_path.exists():
        with open(unknown_path, "w", encoding="utf-8") as f:
            f.write("# Unknown Characters\n\n")

    with open(unknown_path, "r", encoding="utf-8") as f:
        content = f.read()

    if f"- `{char}`" not in content:
        with open(unknown_path, "a", encoding="utf-8") as f:
            f.write(f"- `{char}`\n")


def _has_vowel_or_tone_after(word: str, idx: int) -> bool:
    """Return True if word[idx] is immediately followed by a vowel/tone/silent mark."""
    if idx + 1 >= len(word):
        return False
    nxt = word[idx + 1]
    return nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS or nxt == SILENT_MARK


def _can_form_initial_cluster(word: str, idx_c1: int, has_leading_vowel: bool) -> bool:
    """Determine whether word[idx_c1 : idx_c1 + 2] acts as a 2-consonant syllable onset."""
    if idx_c1 + 1 >= len(word):
        return False
    c1 = word[idx_c1]
    c2 = word[idx_c1 + 1]
    if c1 not in CONSONANTS or c2 not in CONSONANTS:
        return False

    pair = c1 + c2

    # 1. Leading ห before low sonorant (ห นำ)
    if c1 == "ห" and c2 in HO_NAM_SONORANTS:
        # Exception: เห็น / โหน / โหง where there is a leading vowel and c2 is the final consonant
        if has_leading_vowel:
            # With เ/แ/โ, c2 is only a cluster if followed by another vowel, tone mark, or another final consonant
            if idx_c1 + 2 < len(word):
                nxt = word[idx_c1 + 2]
                if nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS or nxt in CONSONANTS:
                    return True
                # With ไ/ใ, there is no final consonant, so ห+sonorant is always ห นำ (e.g. ไหม, ไหล)
                return False
            # At end of word with leading vowel: ไ/ใ -> ห นำ (ไหม, ไหล); เ/แ/โ -> final (โหน)
            return idx_c1 > 0 and word[idx_c1 - 1] in ("ใ", "ไ")
        # Without leading vowel: ห นำ if followed by vowel/tone/final (e.g. หมอ, หมา, หมด, หลับ, หวี)
        if idx_c1 + 2 < len(word):
            nxt = word[idx_c1 + 2]
            if nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS or nxt in ("อ", "ย", "ว"):
                return True
            if nxt in CONSONANTS and not (idx_c1 + 3 < len(word) and word[idx_c1 + 3] == SILENT_MARK):
                return True
        return False

    # 2. Leading อ before ย (อ นำ ย: อย่า อยู่ อย่าง อยาก)
    if pair == "อย" and not has_leading_vowel:
        if idx_c1 + 2 < len(word):
            nxt = word[idx_c1 + 2]
            if nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS or nxt in CONSONANTS:
                # Only for classic อ-นำ-ย words if followed by vowel/tone
                if nxt in ("า", "ู", "่", "้", "๊", "๋"):
                    return True
        return False

    # 3. Silent-R clusters (สร้าง, สระ, สร้อย, เศร้า, ศรี, จริง)
    if pair in SILENT_R_CLUSTERS:
        if idx_c1 + 2 < len(word):
            nxt = word[idx_c1 + 2]
            # สรุป / เจริญ / จริต: รุ/เริ is its own syllable; สร้าง/สระ/จริง/ศรี/เศร้า/สร้อย is cluster
            if nxt in ("า", "ะ", "ี", "ิ", "่", "้", "๊", "๋") or (has_leading_vowel and word[idx_c1 - 1] in ("เ", "แ", "โ", "ไ", "ใ")):
                return True
        return False

    # 4. True clusters (and ทร)
    if pair in TRUE_CLUSTERS or pair == "ทร":
        # Special guard: ว in กว/ขว/คว is only a cluster if there is a leading vowel OR ว is followed by a vowel/tone!
        # Otherwise (กวน, ขวด, ควย), ว is the medial vowel 'ua'!
        if c2 == "ว":
            if has_leading_vowel:
                return True
            if idx_c1 + 2 < len(word):
                nxt = word[idx_c1 + 2]
                if nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS:
                    return True
            return False

        # For ร/ล clusters (กร, กล, ขร, คร, ตร, ปร, ปล, พร, พล, ผล, etc.)
        if has_leading_vowel:
            return True
        if idx_c1 + 2 < len(word):
            nxt = word[idx_c1 + 2]
            # Followed by explicit vowel, tone, or final consonant (e.g. ปลา, ครับ, กลม, กรม, ผลัก)
            # Exception: ผลิต (ผลิ -> ผ+ลิ? No, ผลิต is pha-lit), ตลาด/ตลอด (ตล not in TRUE_CLUSTERS)
            if nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS or nxt in ("อ", SILENT_MARK):
                return True
            # 3 unvowelled consonants like กลม, กรม, พรต -> keep cluster if last consonant is final
            if nxt in CONSONANTS and (idx_c1 + 3 == len(word) or word[idx_c1 + 3] in LEADING_VOWELS):
                return True
        return False

    return False


def parse_syllables(word: str) -> list[str]:
    """Segment a Thai word into orthographic/phonological syllables."""
    syllables = []
    i = 0
    length = len(word)

    while i < length:
        # Handle non-Thai chars (keep existing single-char behavior for non-Thai tests like "123", "Hello")
        if word[i] not in CONSONANTS and word[i] not in LEADING_VOWELS and word[i] not in FOLLOWING_VOWELS and word[i] not in TONE_MARKS and word[i] != SILENT_MARK:
            syllables.append(word[i])
            i += 1
            continue

        start = i
        syllable = ""

        # 1. Optional leading vowel
        has_leading = False
        leading_v = ""
        if word[i] in LEADING_VOWELS:
            has_leading = True
            leading_v = word[i]
            syllable += word[i]
            i += 1

        # 2. Initial consonant(s)
        if i < length and word[i] in CONSONANTS:
            if _can_form_initial_cluster(word, i, has_leading):
                syllable += word[i : i + 2]
                i += 2
            else:
                syllable += word[i]
                i += 1
        elif i < length and word[i] in ("ฤ", "ฦ"):
            syllable += word[i]
            i += 1
            if i < length and word[i] == "ๅ":
                syllable += word[i]
                i += 1

        # Special case: immediately following ์ (karant syllable like ร์, ต์, ว์, ย์)
        if i < length and word[i] == SILENT_MARK:
            syllable += word[i]
            i += 1
            syllables.append(syllable)
            continue

        # 3. Above/below combining vowels and tone marks
        has_explicit_vowel = has_leading
        has_sara_i_above_for_ia = False
        has_sara_ue_for_uea = False
        has_mai_han_akat = False

        while i < length and (word[i] in COMBINING_VOWELS or word[i] in TONE_MARKS):
            ch = word[i]
            if ch in COMBINING_VOWELS:
                has_explicit_vowel = True
            if ch == "ี":
                has_sara_i_above_for_ia = True
            if ch == "ื":
                has_sara_ue_for_uea = True
            if ch == "ั":
                has_mai_han_akat = True
            syllable += ch
            i += 1

        # Karant right after combining vowel (e.g. ธิ์, ตุ์, สิ์)
        if i < length and word[i] == SILENT_MARK:
            syllable += word[i]
            i += 1
            syllables.append(syllable)
            continue

        # 4. Trailing vowel components (ะ, า, ำ, or medial/trailing อ, ย, ว)
        if i < length and word[i] in ("ะ", "า", "ำ"):
            has_explicit_vowel = True
            syllable += word[i]
            i += 1
            # เ-าะ can end with ะ after า
            if word[i - 1] == "า" and i < length and word[i] == "ะ":
                syllable += word[i]
                i += 1
        elif i < length and word[i] == "อ":
            # อ is vowel nucleus in: เ-ือ, ือ, เ-อ, or C+อ(C) when no other vowel present (except อร่อย -> อ+ร่อย)
            if (has_leading and leading_v == "เ") or has_sara_ue_for_uea:
                has_explicit_vowel = True
                syllable += word[i]
                i += 1
            elif not has_explicit_vowel:
                # Check if อ belongs to the next syllable (e.g. อร่อย -> อ + ร่อย, or อะไร)
                # อ belongs to current syllable if there is already an initial consonant != '' and อ is not followed by a following vowel/tone (except tone on current? tone was already consumed)
                if i + 1 < length and (word[i + 1] in FOLLOWING_VOWELS or word[i + 1] in TONE_MARKS):
                    pass  # อ starts next syllable
                elif len(syllable) == 1 and syllable[0] == "อ":
                    # e.g. อา (handled above), ออ -> take second อ if not followed by vowel
                    syllable += word[i]
                    i += 1
                    has_explicit_vowel = True
                elif len([c for c in syllable if c in CONSONANTS]) >= 1:
                    # Wait: in อร่อย, syllable is 'อ', next is 'ร่'. ร has ่ + อ + ย!
                    # In นอน, syllable is 'น', word[i]='อ', next is 'น' (no vowel on น).
                    # So only consume อ as vowel if it's NOT an initial silent อ prefix before a full syllable!
                    if syllable == "อ" and i + 1 < length and word[i + 1] in CONSONANTS:
                        pass
                    else:
                        has_explicit_vowel = True
                        syllable += word[i]
                        i += 1
        elif i < length and word[i] == "ย" and leading_v == "เ" and has_sara_i_above_for_ia:
            # เ-ีย compound vowel
            syllable += word[i]
            i += 1
            if i < length and word[i] == "ะ":
                syllable += word[i]
                i += 1
        elif i < length and word[i] == "ว":
            # ั-ว (ตัว, หัว) or medial ว vowel (สวย, ขวด, ด่วน, กวน) when no other vowel present
            if has_mai_han_akat:
                syllable += word[i]
                i += 1
                if i < length and word[i] == "ะ":
                    syllable += word[i]
                    i += 1
            elif not has_explicit_vowel and i + 1 < length and word[i + 1] in CONSONANTS and not _has_vowel_or_tone_after(word, i):
                # e.g. กวน, สวย, ขวด (ว followed by final consonant)
                has_explicit_vowel = True
                syllable += word[i]
                i += 1

        # 5. Final consonant
        cannot_take_final = (
            (leading_v in ("ใ", "ไ") and not (i + 1 == length and word[i] == "ย"))
            or syllable.endswith("ะ")
            or syllable.endswith("ำ")
            or (syllable.endswith("า") and leading_v == "เ" and not has_mai_han_akat)
        )

        took_final = False
        if not cannot_take_final and i < length and word[i] in CONSONANTS and word[i] != "ห":
            # Internal silent karant followed by real final consonant (e.g. เสิร์ฟ, การ์ด, กอล์ฟ, โยเกิร์ต)
            if (
                i + 2 < length
                and word[i + 1] == SILENT_MARK
                and word[i + 2] in CONSONANTS
                and word[i + 2] != "ห"
                and not _has_vowel_or_tone_after(word, i + 2)
                and (
                    i + 3 == length
                    or word[i + 3] in LEADING_VOWELS
                    or _has_vowel_or_tone_after(word, i + 3)
                    or word[i + 3] not in CONSONANTS
                )
            ):
                syllable += word[i : i + 3]
                i += 3
                took_final = True
            else:
                # Do not steal a consonant that has its own combining/following vowel or tone mark or karant
                next_has_mark = _has_vowel_or_tone_after(word, i)
                if not next_has_mark:
                    # Special check for อ as next syllable's initial (e.g. สะอาด -> สะ + อาด, ไม่เอา -> ไม่ + เอา)
                    if word[i] == "อ" and (i + 1 < length and word[i + 1] in ("า", "ิ", "ี", "ึ", "ื", "ุ", "ู", "ะ", "ั", "ำ", "เ", "แ", "โ", "ใ", "ไ", "ย")):
                        pass
                    elif i + 1 == length or word[i + 1] in CONSONANTS or word[i + 1] in LEADING_VOWELS:
                        # Wait: for unvowelled C1 followed by C2 + C3 (e.g. ถนน -> ถ+นน, ขนม -> ข+นม, นคร -> น+คร, มกรา -> ม+ก+รา)
                        # If current syllable has NO explicit vowel yet, and C2 is followed by another consonant (which itself has no vowel, e.g. ถนน),
                        # or C2 is followed by a vowel (handled by next_has_mark above, wait: what if C2 is followed by C3+vowel? e.g. สบาย: ส + บาย -> บ has า so next_has_mark is True; what about มกรา -> ม + ก + รา!)
                        if not has_explicit_vowel and i + 1 < length and word[i + 1] in CONSONANTS:
                            # Check for 'ทร' karant cluster at end like จันทร์ -> จัน + ทร์
                            if i + 2 < length and word[i + 2] == SILENT_MARK:
                                pass  # e.g. สัตว์ -> สัต + ว์, wait: at i='ต', word[i+1]='ว', word[i+2]='์', so ต IS final of สัต!
                            # If 3 unvowelled consonants in a row (C1 C2 C3), split C1 / C2+C3 (ถนน -> ถ + นน, มกรา -> ม + ก + รา)
                            c_cur = word[i]
                            c_nxt = word[i + 1]
                            if not (c_cur == "ห" and c_nxt in HO_NAM_SONORANTS):
                                # Check if C1 was unvowelled and C2+C3 form a closed syllable at end or before leading vowel
                                # Wait: if word is ถนน: start at ถ (i='น'). word[i+1]='น', word[i+2] is end. Keep ถ separate!
                                # What if word is อักษร: อัก (has_explicit_vowel=True), then ษร (i='ร', end).
                                # What if word is รถยนต์: start at ร (i='ถ'). word[i+1]='ย' which is followed by 'น' and 'ต์'.
                                # In รถยนต์, รถ IS a closed syllable! Look: word[i+1]='ย', word[i+2]='น', word[i+3]='ต', word[i+4]='์'.
                                # Whereas in ถนน: word[i]='น', word[i+1]='น' (end of word -> 3-cons word!).
                                # Heuristic: if entire remaining run of unvowelled consonants from `start` has length == 3 (like ถนน, ขนม, นคร, ตลก),
                                # leave C2+C3 for the next syllable!
                                rem_cons = 0
                                k = i
                                while k < length and word[k] in CONSONANTS and not _has_vowel_or_tone_after(word, k):
                                    rem_cons += 1
                                    k += 1
                                if rem_cons == 2 and (k == length or word[k] in LEADING_VOWELS):
                                    # e.g. ถนน (at ถ, rem_cons=2 -> นน), นคร (at น, rem_cons=2 -> คร), มกราคม (at ม, rem_cons=1? No, ก followed by ร which has า)
                                    pass
                                elif rem_cons >= 2 and word[start : start + 2] == "มก":
                                    pass
                                else:
                                    syllable += word[i]
                                    i += 1
                                    took_final = True
                            else:
                                syllable += word[i]
                                i += 1
                                took_final = True
                        else:
                            # Normal explicit-vowel syllable taking a final consonant
                            # Exception: C2 followed by ์ at end (e.g. เบียร์ -> เบีย + ร์; จันทร์ -> จัน + ทร์; การ์ด -> กา + ร์ + ด)
                            if i + 2 < length and word[i + 2] == SILENT_MARK and not _has_vowel_or_tone_after(word, i + 1):
                                # Take current consonant as final ONLY if current consonant isn't itself the one with ์
                                syllable += word[i]
                                i += 1
                                took_final = True
                            else:
                                syllable += word[i]
                                i += 1
                                took_final = True

        # Attach trailing single silent C + ์ after a final consonant (e.g. รถยนต์ -> รถ + ยนต์, สัตว์)
        if took_final and i + 1 < length and word[i] in CONSONANTS and word[i + 1] == SILENT_MARK:
            syllable += word[i : i + 2]
            i += 2

        if i == start:
            syllable += word[i]
            i += 1

        syllables.append(syllable)

    return syllables


def _split_onset_vowel_final(syllable: str):
    """Extract (initial_char, vowel_chars, final_char, tone_mark, is_silent) from a single Thai syllable."""
    orig_syllable = syllable
    tone_mark = ""
    for ch in syllable:
        if ch in TONE_MARKS or ch == SILENT_MARK:
            tone_mark += ch

    if SILENT_MARK in syllable:
        # Strip silent consonant + optional combining vowel + karant (e.g. ร์, ต์, ธิ์)
        stripped = re.sub(r"[ก-ฮ][\u0e31\u0e34-\u0e3a]?์", "", syllable)
        # If nothing meaningful remains (e.g. ร์, ธิ์, ทร์ -> "ท", ตร์ -> "ต"), entire syllable is silent
        if not stripped or (len(stripped) == 1 and stripped in CONSONANTS):
            cons = [c for c in syllable if c in CONSONANTS]
            if len(cons) >= 2:
                return cons[0], "", cons[-1], SILENT_MARK, True
            elif len(cons) == 1:
                return cons[0], "", "", SILENT_MARK, True
            return "", syllable, "", SILENT_MARK, True
        syllable = stripped

    clean = syllable
    for tm in TONE_MARKS:
        clean = clean.replace(tm, "")
    clean_no_taikhu = clean.replace("็", "")

    # Identify leading vowel
    leading_v = clean_no_taikhu[0] if clean_no_taikhu and clean_no_taikhu[0] in LEADING_VOWELS else ""
    rest = clean_no_taikhu[1:] if leading_v else clean_no_taikhu

    # Extract initial consonant (1 or 2 chars)
    initial_char = ""
    if rest and rest[0] in CONSONANTS:
        if len(rest) >= 2 and rest[1] in CONSONANTS:
            pair = rest[:2]
            if (
                (pair[0] == "ห" and pair[1] in HO_NAM_SONORANTS and (len(rest) > 2 or leading_v in ("ใ", "ไ")))
                or (pair == "อย" and not leading_v and len(rest) > 2)
                or (pair in SILENT_R_CLUSTERS and (len(rest) > 2 or leading_v))
                or (pair in TRUE_CLUSTERS and (pair[1] != "ว" or leading_v or (len(rest) > 2 and rest[2] in FOLLOWING_VOWELS)))
                or (pair == "ทร" and (len(rest) > 2 and (rest[2] in FOLLOWING_VOWELS or leading_v)))
            ):
                initial_char = pair
                rest = rest[2:]
            else:
                initial_char = rest[0]
                rest = rest[1:]
        else:
            initial_char = rest[0]
            rest = rest[1:]

    # Extract final consonant (last consonant in rest, if it's not part of a compound vowel like เ-ีย, ั-ว, อ, or medial ว)
    final_char = ""
    if rest:
        # Check if rest ends with consonant
        if rest[-1] in CONSONANTS:
            is_vowel_part = False
            if rest[-1] == "อ" and (leading_v == "เ" or "ื" in rest or len(rest) == 1):
                is_vowel_part = True
            elif rest[-1] == "ย" and leading_v == "เ" and "ี" in rest and rest.count("ย") == 1:
                is_vowel_part = True
            elif rest[-1] == "ว" and "ั" in rest and rest.count("ว") == 1:
                is_vowel_part = True

            if not is_vowel_part:
                final_char = rest[-1]
                rest = rest[:-1]

    vowel_chars = leading_v + rest
    if "็" in orig_syllable and "็" not in vowel_chars:
        # Keep mai taikhu inside vowel_chars so constructive assembly preserves it (e.g. ก็, เป็น, ล็อค)
        vowel_chars = f"{leading_v}็{rest}"

    return initial_char, vowel_chars, final_char, tone_mark, False


def _transcribe_initial(initial_char: str, syllable: str, initials: dict) -> str:
    if not initial_char:
        return ""
    if len(initial_char) == 2:
        c1, c2 = initial_char[0], initial_char[1]
        if c1 == "ห" and c2 in HO_NAM_SONORANTS:
            return initials.get(c2, "?")
        if initial_char == "อย":
            return initials.get("ย", "j")
        if initial_char in SILENT_R_CLUSTERS:
            return initials.get(c1, "?")
        if initial_char == "ทร":
            if any(syllable.startswith(stem[:2]) for stem in FALSE_S_TR_STEMS) and syllable not in ("ตรวจ", "ตรง"):
                # Heuristic: ทร + า/ง/อ -> s in false cluster stems; default tr unless known s-stem
                pass
        return initials.get(c1, "?") + initials.get(c2, "?")
    return initials.get(initial_char, "?")


def _analyze_syllable(syllable: str, rules: dict, is_last_syl: bool = False, next_syl: str | None = None) -> dict:
    initials = rules.get("initials", {})
    finals = rules.get("finals", {})
    vowels = rules.get("vowels", {})
    compound_vowels = rules.get("compound_vowels", {})

    # Handle non-Thai single-char tokens
    if not any(c in CONSONANTS or c in LEADING_VOWELS or c in FOLLOWING_VOWELS or c in TONE_MARKS or c in ("ฤ", "ฦ", SILENT_MARK) for c in syllable):
        out = syllable if syllable in ALLOWED_CHARS else "?"
        if out == "?":
            _log_unknown(syllable)
        return {
            "raw_syllable": syllable,
            "initial_consonant": "",
            "vowel_pattern": syllable,
            "final_consonant": "",
            "tone_mark": "",
            "transcribed_syllable": out,
        }

    # Handle ฤ / ฤๅ / ฦ
    if "ฤ" in syllable or "ฦ" in syllable:
        sub = syllable.replace("ฤๅ", "รือ").replace("ฦๅ", "รือ").replace("ฤ", "ริ").replace("ฦ", "ริ")
        # Re-analyze normalized form while preserving raw_syllable and constructive Thai slots
        res = _analyze_syllable(sub, rules, is_last_syl, next_syl)
        res["raw_syllable"] = syllable
        if syllable.startswith(("ฤๅ", "ฦๅ")):
            res["initial_consonant"] = f"{syllable[0]} (r)"
            res["vowel_pattern"] = "ๅ (ü)"
        elif syllable[0] in ("ฤ", "ฦ"):
            res["initial_consonant"] = f"{syllable[0]} (r)"
            res["vowel_pattern"] = "(implicit 'i') (i)"
        elif len(syllable) == 2 and syllable[1] in ("ฤ", "ฦ"):
            ini_s = initials.get(syllable[0], "")
            res["initial_consonant"] = f"{syllable[0]} ({ini_s})"
            res["vowel_pattern"] = "(implicit 'i') (ri)"
            res["final_consonant"] = f"{syllable[1]} (r)"
        return res

    # Handle รร (ro han) inside syllable (e.g. ภรร, ธรร, บรร, สรร)
    if "รร" in syllable:
        c1 = syllable[0] if syllable[0] in CONSONANTS else ""
        ini_s = initials.get(c1, "") if c1 else ""
        # Check if followed by a consonant in next syllable or same syllable
        after_rr = re.sub(r"[ก-ฮ][\u0e31\u0e34-\u0e3a]?์", "", syllable.split("รร", 1)[1])
        if after_rr and after_rr[0] in CONSONANTS:
            fin_c = after_rr[0]
            fin_s = finals.get(fin_c, initials.get(fin_c, ""))
            return {
                "raw_syllable": syllable,
                "initial_consonant": f"{c1} ({ini_s})" if c1 else "",
                "vowel_pattern": "ร (a)",
                "final_consonant": f"{fin_c} ({fin_s})",
                "tone_mark": "",
                "transcribed_syllable": f"{ini_s}a{fin_s}",
            }
        # C + รร -> C + a + n
        return {
            "raw_syllable": syllable,
            "initial_consonant": f"{c1} ({ini_s})" if c1 else "",
            "vowel_pattern": "ร (a)",
            "final_consonant": "ร (n)",
            "tone_mark": "",
            "transcribed_syllable": f"{ini_s}an",
        }

    initial_char, vowel_chars, final_char, tone_mark, is_silent = _split_onset_vowel_final(syllable)

    if is_silent:
        ini_disp = f"{initial_char} ()" if initial_char else ""
        fin_disp = f"{final_char} ()" if final_char else ""
        return {
            "raw_syllable": syllable,
            "initial_consonant": ini_disp,
            "vowel_pattern": "(implicit 'a') ()" if initial_char and not final_char else "(implicit 'o') ()",
            "final_consonant": fin_disp,
            "tone_mark": SILENT_MARK,
            "transcribed_syllable": "",
        }

    ini_str = _transcribe_initial(initial_char, syllable, initials)

    # Resolve vowel sound and display pattern
    all_vowels = {**compound_vowels}
    for k, v in vowels.items():
        if len(k) > 1 and k not in all_vowels:
            all_vowels[k] = v

    vowel_pattern_disp = vowel_chars
    v_snd = ""

    if not vowel_chars and final_char:
        if final_char == "ร":
            # C + ร without vowel -> -ón (อักษร -> son, นคร -> khón, พร -> phón)
            v_snd = "ó"
            vowel_pattern_disp = "(implicit 'o') (ó)"
        else:
            v_snd = "o"
            vowel_pattern_disp = "(implicit 'o') (o)"
    elif not vowel_chars and not final_char:
        if initial_char == "บ":
            v_snd = "o"
            vowel_pattern_disp = "(implicit 'o') (o)"
        else:
            v_snd = "a"
            vowel_pattern_disp = "(implicit 'a') (a)"
    elif vowel_chars == "็":
        v_snd = "o"
        vowel_pattern_disp = "็ (o)"
    else:
        v_work = vowel_chars.replace("็", "")
        if v_work == "เอ":
            v_snd = "é"
        elif v_work == "เาะ":
            v_snd = "o"
        elif v_work == "เอะ":
            v_snd = "ö"
        elif v_work == "เียะ":
            v_snd = "ija"
        elif v_work == "เีย":
            v_snd = "ia"
        elif v_work == "เือะ":
            v_snd = "uja"
        elif v_work == "เือ":
            v_snd = "úa"
        elif v_work == "ัวะ":
            v_snd = "ua"
        elif v_work == "ัว":
            v_snd = "úa"
        elif v_work == "ว":
            v_snd = "ua"
        elif v_work == "เิ":
            v_snd = "ö"
        elif v_work == "เอา" or v_work == "เา":
            v_snd = "ao"
        elif v_work == "ือ":
            v_snd = "ü"
        else:
            tmp = v_work
            for v_match, v_rep in sorted(all_vowels.items(), key=lambda x: len(x[0]), reverse=True):
                if v_match in tmp:
                    tmp = tmp.replace(v_match, v_rep)
            for c in tmp:
                if c in vowels:
                    v_snd += vowels[c]
                elif c in ALLOWED_CHARS:
                    v_snd += c
                elif c in initials:
                    v_snd += initials[c]
                else:
                    v_snd += "?"
                    _log_unknown(c)

        v_snd = v_snd.replace("อ", "ó").replace("ว", "u").replace("ย", "j").replace("óó", "ó").replace("aa", "a")
        vowel_pattern_disp = f"{vowel_chars} ({v_snd})"

    # Mai taikhu shortening
    if "็" in syllable:
        short_map = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "ý": "y"}
        for long_v, short_v in short_map.items():
            v_snd = v_snd.replace(long_v, short_v)
        if vowel_chars != "็":
            vowel_pattern_disp = f"{vowel_chars} ({v_snd})"

    # Czech d/t/n/l + i/í -> y/ý normalization
    if ini_str in ("d", "t", "n", "l"):
        if v_snd.startswith("i"):
            v_snd = "y" + v_snd[1:]
        elif v_snd.startswith("í"):
            v_snd = "ý" + v_snd[1:]

    # Final consonant resolution
    final_snd = ""
    if final_char:
        if final_char == initial_char and v_snd == "o" and not vowel_chars:
            # Double identical consonant rule (e.g. บบ -> bob)
            final_snd = initials.get(final_char, "?")
        elif final_char in finals:
            final_snd = finals[final_char]
            if v_snd.endswith("j") and final_snd == "j":
                final_snd = ""
        elif final_char in initials:
            final_snd = initials[final_char]
            if v_snd.endswith("j") and final_snd == "j":
                final_snd = ""
        else:
            final_snd = "?"
            _log_unknown(final_char)

    transcribed = f"{ini_str}{v_snd}{final_snd}"

    return {
        "raw_syllable": syllable,
        "initial_consonant": f"{initial_char} ({ini_str})" if initial_char else "",
        "vowel_pattern": vowel_pattern_disp,
        "final_consonant": f"{final_char} ({final_snd})" if final_char else "",
        "tone_mark": tone_mark,
        "transcribed_syllable": transcribed,
    }


def _join_tokens_cleanly(tokens: list[str]) -> str:
    """Join transcribed word/punctuation tokens without stray spaces around punctuation."""
    out = ""
    for tok in tokens:
        if not tok:
            continue
        if not out:
            out = tok
        elif tok in (",", ".", ")", "]", "?", "!", "…"):
            out += tok
        elif out.endswith(("(", "[")):
            out += tok
        elif tok == "/" or out.endswith("/"):
            out += f" {tok}" if not out.endswith(" ") else tok
        else:
            out += f" {tok}"
    # Strip trailing '.' per transcription_rules.md while keeping '?' or '!'
    if out.endswith(".") and not out.endswith("…"):
        out = out[:-1]
    return out.strip()


def _tokenize_thai_input(thai_word: str, lookup: dict, rules: dict) -> list[str]:
    cleaned_word = normalize_thai_text(thai_word.strip()).replace(PHINTHU, "")
    thai_word_spaced = cleaned_word.replace("ๆ", " ๆ ")
    spaced_words = thai_word_spaced.split()

    tokens = []
    for sw in spaced_words:
        if sw == "ๆ":
            tokens.append(sw)
        else:
            if subword_tokenize:
                tokens.extend(subword_tokenize(sw, engine="dict"))
            else:
                tokens.append(sw)

    # Greedy longest match against lookup / exceptions
    exceptions = rules.get("exceptions", {})
    merged_tokens = []
    i = 0
    while i < len(tokens):
        if tokens[i].strip() == "":
            i += 1
            continue
        matched = False
        for j in range(len(tokens), i, -1):
            cand = "".join(tokens[i:j])
            if cand in lookup or cand in exceptions:
                merged_tokens.append(cand)
                i = j
                matched = True
                break
        if not matched:
            merged_tokens.append(tokens[i])
            i += 1
    return merged_tokens


def transcribe(thai_word, rules):
    thai_word = thai_word.strip()
    if not thai_word:
        return ""

    lookup = load_lookup()
    if thai_word in lookup:
        return lookup[thai_word]

    exceptions = rules.get("exceptions", {})
    if thai_word in exceptions:
        return exceptions[thai_word]

    # Also check normalized form in lookup/exceptions (handles PUA/decomposed inputs)
    norm_word = normalize_thai_text(thai_word)
    if norm_word in lookup:
        return lookup[norm_word]
    if norm_word in exceptions:
        return exceptions[norm_word]

    logger.info(f"Rule engine applied for: {thai_word.replace(chr(10), '').replace(chr(13), '')}")

    merged_tokens = _tokenize_thai_input(thai_word, lookup, rules)
    res = []

    for w in merged_tokens:
        w = w.strip()
        if not w:
            continue

        if w == "ๆ":
            if res:
                res.append(res[-1])
            continue

        if w in lookup:
            res.append(lookup[w])
            continue

        if w in exceptions:
            res.append(exceptions[w])
            continue

        # False ทร -> s stems check at token level
        if w.startswith(FALSE_S_TR_STEMS):
            w_proc = "ซ" + w[2:]
        else:
            w_proc = w

        syllables = parse_syllables(w_proc)
        out_word = ""
        for idx, syl in enumerate(syllables):
            nxt = syllables[idx + 1] if idx + 1 < len(syllables) else None
            info = _analyze_syllable(syl, rules, is_last_syl=(idx == len(syllables) - 1), next_syl=nxt)
            out_word += info["transcribed_syllable"]

        if out_word:
            res.append(out_word)

    return _join_tokens_cleanly(res)


def explain_word_structure(thai_word, rules):
    thai_word = normalize_thai_text(thai_word.strip()).replace(PHINTHU, "")
    thai_word_spaced = thai_word.replace("ๆ", " ๆ ")
    spaced_words = thai_word_spaced.split()

    tokens = []
    for sw in spaced_words:
        if sw == "ๆ":
            tokens.append(sw)
        else:
            if subword_tokenize:
                tokens.extend(subword_tokenize(sw, engine="dict"))
            else:
                tokens.append(sw)

    breakdown = []
    for word_token in tokens:
        word_token = word_token.strip()
        if not word_token:
            continue
        if word_token == "ๆ":
            breakdown.append({
                "raw_syllable": "ๆ",
                "initial_consonant": "",
                "vowel_pattern": "",
                "final_consonant": "",
                "tone_mark": "",
                "transcribed_syllable": "jamok",
            })
            continue

        syllables = parse_syllables(word_token)
        for idx, syl in enumerate(syllables):
            if not syl.strip():
                continue
            nxt = syllables[idx + 1] if idx + 1 < len(syllables) else None
            info = _analyze_syllable(syl, rules, is_last_syl=(idx == len(syllables) - 1), next_syl=nxt)
            breakdown.append(info)

    return breakdown
