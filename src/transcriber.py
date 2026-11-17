import json
import logging
import re
from pathlib import Path

try:
    from pythainlp.tokenize import subword_tokenize, word_tokenize
except ImportError:
    subword_tokenize = None
    word_tokenize = None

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
    "ทว",
    "ปร", "ปล",
    "ผร", "ผล",
    "พร", "พล",
    "บร", "บล",
    "ฟร", "ฟล",
    "ดร",
}

# False clusters where ทร sounds like s (handled contextually)
SILENT_R_CLUSTERS = {"ศร", "สร", "จร", "ซร"}
HO_NAM_SONORANTS = set("งญนมยรลว")
# Czech "hard" consonants are followed by y/ý (not i/í) in Czech spelling; train.json follows this
# convention (thý, khýjan, rýt, nýp, kyn) while soft/neutral consonants keep i (sip, lin, mí, čú, džin).
# Slovak also palatalizes l before i/í (li -> ľi), so Slovak uses y/ý after l as well.
HARD_CONSONANT_ENDINGS_CZ = set("hkrdtng")
HARD_CONSONANT_ENDINGS_SK = set("hkrdtnlg")

# Prefix consonants that commonly take a displaced leading vowel (เ/แ/โ) in อักษรนำ
DISPLACED_PREFIX_CONSONANTS = set("ขฉถผฝส")
# False ทร -> s stems (matched anywhere inside a word token)
FALSE_S_TR_STEMS = ("ทราย", "ทรง", "ทราบ", "ทรัพ", "ทรวง", "ไทร", "ทรุด", "โทรม", "อินทรี", "พุทรา", "มัทรี", "แทรก", "ทราม")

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
    # Strip stray spaces before Thai combining vowels, tone marks, or karant
    text = re.sub(r"\s+([\u0e31\u0e34-\u0e3a\u0e47-\u0e4e])", r"\1", text)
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
        # Without leading vowel: ห + ว + final consonant (หวง, หวน, หวด) uses ว as medial 'úa', not onset หว
        if idx_c1 + 2 < len(word):
            nxt = word[idx_c1 + 2]
            if c2 == "ว":
                return nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS or nxt == "อ"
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
        if pair == "จร":
            return word[idx_c1:].startswith("จริง")
        if idx_c1 + 2 < len(word):
            nxt = word[idx_c1 + 2]
            # สรุป / เจริญ / จริต: รุ/เริ is its own syllable; สร้าง/สระ/ศรี/เศร้า/สร้อย is cluster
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

        # Guard ผล/ผร: only cluster when followed by an explicit vowel/tone or leading vowel (ผลัก, ผลิ, โผล่),
        # never when ล is final consonant (ผล, ผลบวก, ผลต่าง, ผลไม้ -> phon).
        if pair in ("ผล", "ผร"):
            if has_leading_vowel:
                return True
            return idx_c1 + 2 < len(word) and (word[idx_c1 + 2] in FOLLOWING_VOWELS or word[idx_c1 + 2] in TONE_MARKS)

        # Guard ทว: only cluster before explicit vowel (ทวีป -> thvíp, ทวาร -> thván), not medial ว (ทวน -> thúan)
        if pair == "ทว":
            return idx_c1 + 2 < len(word) and word[idx_c1 + 2] in FOLLOWING_VOWELS

        # Guard บร: avoid false clustering in โบราณ and บริ- (บริจาค, บริษัท) while keeping เบรก, บรอคเคอลี่
        if pair == "บร":
            if has_leading_vowel and idx_c1 > 0 and word[idx_c1 - 1 : idx_c1 + 4] == "โบราณ":
                return False
            if idx_c1 + 2 < len(word) and word[idx_c1 + 2] == "ิ":
                return False

        # Guard ทร: โทร- (โทรศัพท์, โทรทัศน์) is ท+โ followed by linking ร (thóra-), never cluster ทร
        if pair == "ทร" and has_leading_vowel and idx_c1 > 0 and word[idx_c1 - 1] == "โ":
            return False

        # For ร/ล clusters (กร, กล, ขร, คร, ตร, ปร, ปล, พร, พล, etc.)
        if has_leading_vowel:
            return True
        if idx_c1 + 2 < len(word):
            nxt = word[idx_c1 + 2]
            # Followed by explicit vowel, tone, or medial ว + final consonant (e.g. ปลา, ครับ, ตรวจ, กรวด)
            if nxt in FOLLOWING_VOWELS or nxt in TONE_MARKS or nxt in ("อ", SILENT_MARK):
                return True
            if nxt == "ว" and idx_c1 + 3 < len(word) and word[idx_c1 + 3] in CONSONANTS:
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
            # อ is vowel nucleus in: เ-ือ, ือ, เ-อ, ็-อ (ล็อค, ช็อก), or C+อ(C) when no other vowel present (except อร่อย -> อ+ร่อย)
            has_only_taikhu = syllable.endswith("็") and not has_leading and not has_mai_han_akat and not has_sara_i_above_for_ia and not has_sara_ue_for_uea
            if (has_leading and leading_v == "เ") or has_sara_ue_for_uea or (has_only_taikhu and i + 1 < length and word[i + 1] in CONSONANTS):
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
            # Do not steal a consonant that has its own combining/following vowel or tone mark or karant
            next_has_mark = _has_vowel_or_tone_after(word, i)
            if not next_has_mark:
                # Special check for อ as next syllable's initial (e.g. สะอาด -> สะ + อาด, ไม่เอา -> ไม่ + เอา)
                if word[i] == "อ" and (i + 1 < length and word[i + 1] in ("า", "ิ", "ี", "ึ", "ื", "ุ", "ู", "ะ", "ั", "ำ", "เ", "แ", "โ", "ใ", "ไ", "ย")):
                    pass
                elif i + 1 == length or word[i + 1] in CONSONANTS or word[i + 1] in LEADING_VOWELS:
                    if not has_explicit_vowel and i + 1 < length and word[i + 1] in CONSONANTS:
                        # If รร (ro han) starts at i+1 (e.g. สวรรค์, ธรรม), leave word[i] to open the รร syllable
                        if i + 2 < length and word[i + 1] == "ร" and word[i + 2] == "ร":
                            pass
                        else:
                            c_cur = word[i]
                            c_nxt = word[i + 1]
                            if not (c_cur == "ห" and c_nxt in HO_NAM_SONORANTS):
                                rem_cons = 0
                                k = i
                                while k < length and word[k] in CONSONANTS and not _has_vowel_or_tone_after(word, k):
                                    rem_cons += 1
                                    k += 1
                                if rem_cons == 2 and (k == length or word[k] in LEADING_VOWELS):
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
                        # Explicit-vowel syllable taking a final consonant: do not steal the onset of a trailing
                        # unvowelled CoC syllable (e.g. ภา+คม, กา+ยน, กา+กร), except silent-ร tails (บัตร, เพชร, จักร)
                        is_trailing_coc = (
                            has_explicit_vowel
                            and i + 1 < length
                            and word[i + 1] in CONSONANTS
                            and not _has_vowel_or_tone_after(word, i + 1)
                            and (i + 2 == length or word[i + 2] in LEADING_VOWELS or word[i + 2] not in CONSONANTS)
                            and not (word[i + 1] == "ร" and (word[i] in ("ต", "ท", "ช") or (word[i] == "ก" and "ั" in syllable)))
                        )
                        # In polysyllabic Sanskrit โทร- compounds (โทรศัพท์, โทรทัศน์, โทรเลข), ร is linking -ra-, not final -n
                        is_thora_prefix = (
                            syllable == "โท"
                            and word[i] == "ร"
                            and i + 1 < length
                            and (word[i + 1] in CONSONANTS or word[i + 1] in LEADING_VOWELS)
                        )
                        # After a long open vowel (า, ี, ู, เ, แ, โ), do not steal C1 of a following cluster (ราตรี -> รา+ตรี)
                        starts_cluster = (
                            has_explicit_vowel
                            and any(v in syllable for v in ("า", "ี", "ู", "เ", "แ", "โ"))
                            and not has_mai_han_akat
                            and _can_form_initial_cluster(word, i, False)
                        )
                        if not is_trailing_coc and not is_thora_prefix and not starts_cluster:
                            syllable += word[i]
                            i += 1
                            took_final = True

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
        # If nothing meaningful remains (e.g. ร์, ดิ์, ทร์ -> "ท", ตร์ -> "ต"), entire syllable is silent
        if not stripped or (len(stripped) == 1 and stripped in CONSONANTS):
            cons = [c for c in syllable if c in CONSONANTS]
            comb_v = "".join(c for c in syllable if c in COMBINING_VOWELS)
            if len(cons) >= 2:
                return cons[0], comb_v, cons[-1], SILENT_MARK, True
            elif len(cons) == 1:
                return cons[0], comb_v, "", SILENT_MARK, True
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
            # If a tone mark separates rest[0] and rest[1] in the original syllable (e.g. แก้ว), it's not a cluster
            c1_pos = orig_syllable.find(rest[0])
            c2_pos = orig_syllable.find(rest[1], c1_pos + 1) if c1_pos != -1 else -1
            has_mid_tone = c1_pos != -1 and c2_pos != -1 and any(ch in TONE_MARKS for ch in orig_syllable[c1_pos + 1 : c2_pos])
            allow_pair = not has_mid_tone and (leading_v != "" or len(rest) > 2)
            if allow_pair and (
                (
                    pair[0] == "ห"
                    and pair[1] in HO_NAM_SONORANTS
                    and (len(rest) > 2 or leading_v in ("ใ", "ไ"))
                    and (pair[1] != "ว" or leading_v or (len(rest) > 2 and (rest[2] in FOLLOWING_VOWELS or rest[2] == "อ")))
                )
                or (pair == "อย" and not leading_v and len(rest) > 2)
                or (
                    pair in SILENT_R_CLUSTERS
                    and (pair != "จร" or orig_syllable.startswith("จริง"))
                    and (len(rest) > 2 or leading_v)
                )
                or (
                    pair in TRUE_CLUSTERS
                    and (pair[1] != "ว" or leading_v or (len(rest) > 2 and rest[2] in FOLLOWING_VOWELS))
                    and (pair != "ทว" or (len(rest) > 2 and rest[2] in FOLLOWING_VOWELS))
                    and (pair not in ("ผล", "ผร") or leading_v or (len(rest) > 2 and rest[2] in FOLLOWING_VOWELS))
                    and (pair != "บร" or (orig_syllable != "โบราณ" and not (len(rest) > 2 and rest[2] == "ิ")))
                    and (pair != "ทร" or not (leading_v == "โ"))
                )
                or (pair == "ทร" and leading_v != "โ" and (len(rest) > 2 and (rest[2] in FOLLOWING_VOWELS or leading_v)))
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


def _hard_consonants(rules: dict, lang: str = "cz") -> set[str]:
    key = "hard_consonants_sk" if lang == "sk" else "hard_consonants_cz"
    configured = rules.get(key)
    if configured:
        return set(configured)
    return HARD_CONSONANT_ENDINGS_SK if lang == "sk" else HARD_CONSONANT_ENDINGS_CZ


def czph_to_skph(text: str) -> str:
    """Convert Czech phonetic output to Slovak by hardening li/lí -> ly/lý (Slovak softens li -> ľi)."""
    return re.sub(r"l([ií])", lambda m: "ly" if m.group(1) == "i" else "lý", text)


def _analyze_syllable(
    syllable: str,
    rules: dict,
    is_last_syl: bool = False,
    next_syl: str | None = None,
    prev_syl: str | None = None,
    lang: str = "cz",
) -> dict:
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

    # Silent trailing Sanskrit ร after dental/palatal stops (บัตร, เพชร, สมุทร, เมตร, ลิตร, สูตร) or จักร
    if syllable == "ร" and is_last_syl and prev_syl and (
        prev_syl[-1] in ("ต", "ท", "ช") or (prev_syl[-1] == "ก" and "ั" in prev_syl)
    ):
        return {
            "raw_syllable": syllable,
            "initial_consonant": "ร ()",
            "vowel_pattern": "",
            "final_consonant": "",
            "tone_mark": "",
            "transcribed_syllable": "",
        }

    # Final coda consonant split off after a karant syllable (e.g. เสิ+ร์+ฟ, กอ+ล์+ฟ, กา+ร์+ด, โย+เกิ+ร์+ต)
    if prev_syl and SILENT_MARK in prev_syl and len(syllable) == 1 and syllable in CONSONANTS:
        fin_s = finals.get(syllable, initials.get(syllable, ""))
        return {
            "raw_syllable": syllable,
            "initial_consonant": "",
            "vowel_pattern": "",
            "final_consonant": f"{syllable} ({fin_s})",
            "tone_mark": "",
            "transcribed_syllable": fin_s,
        }

    # Handle ฤ / ฤๅ / ฦ
    if "ฤ" in syllable or "ฦ" in syllable:
        sub = syllable.replace("ฤๅ", "รู").replace("ฦๅ", "รู").replace("ฤ", "รุ").replace("ฦ", "รุ")
        # Re-analyze normalized form while preserving raw_syllable and constructive Thai slots
        res = _analyze_syllable(sub, rules, is_last_syl, next_syl, prev_syl=prev_syl, lang=lang)
        res["raw_syllable"] = syllable
        if syllable.startswith(("ฤๅ", "ฦๅ")):
            res["initial_consonant"] = f"{syllable[0]} (r)"
            res["vowel_pattern"] = "ๅ (ú)"
        elif syllable[0] in ("ฤ", "ฦ"):
            res["initial_consonant"] = f"{syllable[0]} (r)"
            res["vowel_pattern"] = "(implicit 'u') (u)"
        elif len(syllable) == 2 and syllable[1] in ("ฤ", "ฦ"):
            ini_s = initials.get(syllable[0], "")
            res["initial_consonant"] = f"{syllable[0]} ({ini_s})"
            res["vowel_pattern"] = "(implicit 'u') (ru)"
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
            v_snd = "e"
        elif v_work in compound_vowels:
            # Whole-pattern compound vowels (เ-ีย, เ-ือ, ั-ว, medial ว, เ-ิ, เ-า, ือ) come from spec/rules.json
            v_snd = compound_vowels[v_work]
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

    # Czech/Slovak hard-consonant spelling: i/í -> y/ý after hard consonants
    if ini_str and ini_str[-1] in _hard_consonants(rules, lang):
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


# Word segmentation. pythainlp "newmm" yields semantic words (สำคัญ -> samkhan, not sam khan, which the
# syllable-level "dict" subword engine produced), but it also glues lexicalised compounds
# (สีชมพู, ตัวเลข, ขับรถ) that train.json spaces. Each newmm token is therefore further split when it
# decomposes completely into >= 2 dictionary words (fewest pieces wins, applied recursively).
WORD_ENGINE = "newmm"
_MAX_WORD_LEN = 20
_THAI_WORDS = None


def _thai_words() -> set:
    """Dictionary used to split newmm compounds, minus bound syllables listed in spec/rules.json."""
    global _THAI_WORDS
    if _THAI_WORDS is None:
        try:
            from pythainlp.corpus import thai_words

            words = set(thai_words())
        except ImportError:
            words = set()
        bound = load_rules().get("segmentation", {}).get("bound_syllables", [])
        _THAI_WORDS = words - set(bound)
    return _THAI_WORDS


def _is_valid_split_piece(piece: str) -> bool:
    """Reject tiny 1-2 char orthographic fragments that pythainlp's dictionary includes."""
    if len(piece) <= 1:
        return False
    if len(piece) == 2:
        # Reject 2-char เ/แ+C bound prefixes (เส, แส, เพ, ...), tone-marked 2-char fragments (บ่), and non-word pairs
        if piece[0] in ("เ", "แ") or piece[1] in TONE_MARKS:
            return False
        if piece in ("อย", "มก"):
            return False
    return True


def _split_compound(tok: str, depth: int = 0) -> list[str]:
    """Split tok into the fewest (>= 2) dictionary words that cover it exactly, recursively."""
    words = _thai_words()
    keep = set(load_rules().get("segmentation", {}).get("keep_compounds", []))
    n = len(tok)
    if n < 3 or depth > 3 or not words or tok in keep:
        return [tok]
    tok_syls = parse_syllables(tok)
    if len(tok_syls) <= 1:
        return [tok]
    best = [None] * (n + 1)
    best[0] = []
    for i in range(n):
        if best[i] is None:
            continue
        for j in range(i + 1, min(n, i + _MAX_WORD_LEN) + 1):
            piece = tok[i:j]
            if (i, j) == (0, n) or piece not in words or not _is_valid_split_piece(piece):
                continue
            cand = best[i] + [piece]
            if best[j] is None or len(cand) < len(best[j]):
                best[j] = cand
    parts = best[n]
    if not parts or len(parts) < 2:
        return [tok]
    # Reject splits that tear a single syllable across two pieces (e.g. บรอค -> บร+อค)
    if sum(len(parse_syllables(p)) for p in parts) != len(tok_syls):
        return [tok]
    out = []
    for p in parts:
        out.extend(_split_compound(p, depth + 1))
    return out


def segment_words(text: str) -> list[str]:
    """Split Thai text into word tokens (whitespace dropped, ๆ kept as its own token)."""
    tokens = []
    for sw in text.replace("ๆ", " ๆ ").split():
        if sw == "ๆ":
            tokens.append(sw)
        elif WORD_ENGINE == "newmm" and word_tokenize:
            for tok in word_tokenize(sw, engine="newmm", keep_whitespace=False):
                if tok.strip():
                    tokens.extend(_split_compound(tok))
        elif subword_tokenize:
            tokens.extend(subword_tokenize(sw, engine="dict"))
        else:
            tokens.append(sw)
    return tokens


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
        elif out.endswith(("(", "[", "…")):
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
    tokens = segment_words(cleaned_word)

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


def _expand_ro_han(word: str) -> str:
    """Expand รร (ro han) into phonetic Thai spelling prior to syllable parsing."""
    if "รร" not in word:
        return word
    if "ภรรยา" in word:
        word = word.replace("ภรรยา", "พันระยา")
    out = []
    i = 0
    n = len(word)
    while i < n:
        if i + 2 < n and word[i] in CONSONANTS and word[i + 1 : i + 3] == "รร":
            # Do not expand when the second ร carries its own vowel/tone (e.g. จักรราศี)
            if i + 3 < n and (word[i + 3] in FOLLOWING_VOWELS or word[i + 3] in TONE_MARKS):
                out.append(word[i])
                i += 1
                continue
            c1 = word[i]
            after = i + 3
            # C1 + รร + C2 + ์ (ครรภ์, สวรรค์, อัศจรรย์) -> C1 + ัน
            if after + 1 < n and word[after] in CONSONANTS and word[after + 1] == SILENT_MARK:
                out.append(c1 + "ัน")
                i = after + 2
                continue
            # C1 + รร + C2 (where C2 is unvowelled and not followed by karant)
            if after < n and word[after] in CONSONANTS and not _has_vowel_or_tone_after(word, after):
                c2 = word[after]
                if after + 1 == n or word[after + 1] in LEADING_VOWELS or word[after + 1] not in CONSONANTS:
                    # Final C2 (กรรม, วรรษ, พรรณ) -> C1 + ั + C2
                    out.append(c1 + "ั" + c2)
                    i = after + 1
                    continue
                # Medial C2 followed by another syllable (ธรรมชาติ, สรรพนาม, วรรณยุกต์) -> C1 + ั + C2 + C2 + ะ
                out.append(c1 + "ั" + c2 + c2 + "ะ")
                i = after + 1
                continue
            # C1 + รร followed by another syllable or end (บรรทุก, บรรทัด, กรรไกร) -> C1 + ัน
            out.append(c1 + "ัน")
            i = after
            continue
        out.append(word[i])
        i += 1
    return "".join(out)


def _preprocess_for_rules(w: str) -> str:
    """Apply phonological normalizations (false ทร, รร, displaced leading vowels) before syllable parsing."""
    if len(w) > 1 and w.endswith("ฯ") and w != "ฯลฯ":
        w = w.rstrip("ฯ")
    for stem in FALSE_S_TR_STEMS:
        if stem in w:
            w = w.replace(stem, "ซ" + stem[2:])
    w = _expand_ro_han(w)
    # Displaced leading vowel in อักษรนำ (e.g. แผนก -> ผะแนก, แมลง -> มะแลง, แสดง -> สะแดง, เสมอ -> สะเมอ, เจริญ -> จะเริญ)
    if len(w) >= 4 and w[0] in ("เ", "แ", "โ") and (
        w[1] in DISPLACED_PREFIX_CONSONANTS
        or (w[1] == "ม" and w[2] == "ล")
        or (w[1] == "จ" and w[2] == "ร")
    ) and w[2] in CONSONANTS:
        if not _can_form_initial_cluster(w, 1, True):
            if w[3] in FOLLOWING_VOWELS or w[3] in TONE_MARKS or w[3] in CONSONANTS:
                w = w[1] + "ะ" + w[0] + w[2:]
    return w


def transcribe(thai_word, rules, lang: str = "cz"):
    thai_word = thai_word.strip()
    if not thai_word:
        return ""

    def _finish(txt: str) -> str:
        return czph_to_skph(txt) if lang == "sk" else txt

    lookup = load_lookup()
    if thai_word in lookup:
        return _finish(lookup[thai_word])

    exceptions = rules.get("exceptions", {})
    if thai_word in exceptions:
        return _finish(exceptions[thai_word])

    # Also check normalized form in lookup/exceptions (handles PUA/decomposed inputs)
    norm_word = normalize_thai_text(thai_word)
    if norm_word in lookup:
        return _finish(lookup[norm_word])
    if norm_word in exceptions:
        return _finish(exceptions[norm_word])

    logger.info(f"Rule engine applied for: {thai_word.replace(chr(10), '').replace(chr(13), '')}")

    merged_tokens = _tokenize_thai_input(thai_word, lookup, rules)
    initials = rules.get("initials", {})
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
            res.append(_finish(lookup[w]))
            continue

        if w in exceptions:
            res.append(_finish(exceptions[w]))
            continue

        # Standalone single consonant letter (e.g. ก ไก่ -> kó kaj)
        if len(w) == 1 and w in CONSONANTS:
            res.append("ó" if w == "อ" else initials.get(w, "?") + "ó")
            continue

        w_proc = _preprocess_for_rules(w)
        syllables = parse_syllables(w_proc)
        out_word = ""
        for idx, syl in enumerate(syllables):
            nxt = syllables[idx + 1] if idx + 1 < len(syllables) else None
            prv = syllables[idx - 1] if idx > 0 else None
            info = _analyze_syllable(
                syl,
                rules,
                is_last_syl=(idx == len(syllables) - 1),
                next_syl=nxt,
                prev_syl=prv,
                lang=lang,
            )
            out_word += info["transcribed_syllable"]

        if out_word:
            res.append(out_word)

    return _join_tokens_cleanly(res)


def explain_word_structure(thai_word, rules, lang: str = "cz"):
    thai_word = normalize_thai_text(thai_word.strip()).replace(PHINTHU, "")
    tokens = segment_words(thai_word)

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
            prv = syllables[idx - 1] if idx > 0 else None
            info = _analyze_syllable(
                syl,
                rules,
                is_last_syl=(idx == len(syllables) - 1),
                next_syl=nxt,
                prev_syl=prv,
                lang=lang,
            )
            breakdown.append(info)

    return breakdown
