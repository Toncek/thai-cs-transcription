import json
import os
import argparse
from collections import Counter
import re

CONSONANTS_META = {
    'ก': {'name': 'ก ไก่ (k kài)', 'meaning': 'kuře/chicken', 'class': 'mid', 'hint': 'Draw from bottom left, up and over like a chicken beak, down.', 'expl_cs': 'Střední souhláska, čte se jako K.', 'expl_en': 'Mid class consonant, read as K.'},
    'ข': {'name': 'ข ไข่ (kh khài)', 'meaning': 'vejce/egg', 'class': 'high', 'hint': 'Small loop at top, down and curve up to the right.', 'expl_cs': 'Vysoká souhláska, čte se jako KH (s přídechem).', 'expl_en': 'High class consonant, read as KH (aspirated).'},
    'ฃ': {'name': 'ฃ ขวด (kh khùat)', 'meaning': 'láhev/bottle (obsolete)', 'class': 'high', 'hint': 'Like ข but with an indented loop at the top.', 'expl_cs': 'Zastaralá vysoká souhláska (nahrazena ข).', 'expl_en': 'Obsolete high class consonant (replaced by ข).'},
    'ค': {'name': 'ค ควาย (kh khwaai)', 'meaning': 'buvol/water buffalo', 'class': 'low', 'hint': 'Loop outside left, down, up and curve right.', 'expl_cs': 'Nízká souhláska, čte se jako KH.', 'expl_en': 'Low class consonant, read as KH.'},
    'ฅ': {'name': 'ฅ คน (kh khon)', 'meaning': 'osoba/person (obsolete)', 'class': 'low', 'hint': 'Like ค but with an indented top curve.', 'expl_cs': 'Zastaralá nízká souhláska (nahrazena ค).', 'expl_en': 'Obsolete low class consonant (replaced by ค).'},
    'ฆ': {'name': 'ฆ ระฆัง (kh rá-khang)', 'meaning': 'zvon/bell', 'class': 'low', 'hint': 'Double loop at top, down and loop at bottom right.', 'expl_cs': 'Nízká souhláska (zřídkavá), čte se jako KH.', 'expl_en': 'Rare low class consonant, read as KH.'},
    'ง': {'name': 'ง งู (ng nguu)', 'meaning': 'had/snake', 'class': 'low', 'hint': 'Simple hook starting with a top loop.', 'expl_cs': 'Na začátku slabiky čteme jako G, na konci jako NG.', 'expl_en': 'Initial G, final NG.'},
    'จ': {'name': 'จ จาน (j jaan)', 'meaning': 'talíř/plate', 'class': 'mid', 'hint': 'Loop at bottom left, slanting up and curving left.', 'expl_cs': 'Střední souhláska, čte se jako DŽ na začátku a T na konci.', 'expl_en': 'Mid class, initial DŽ, final T.'},
    'ฉ': {'name': 'ฉ ฉิ่ง (ch chìng)', 'meaning': 'činelky/cymbals', 'class': 'high', 'hint': 'Like จ but with an extra lower loop on the right.', 'expl_cs': 'Vysoká souhláska, čte se jako Č.', 'expl_en': 'High class, initial Č.'},
    'ช': {'name': 'ช ช้าง (ch cháang)', 'meaning': 'slon/elephant', 'class': 'low', 'hint': 'Like ข but with a tail swinging up for the elephant trunk.', 'expl_cs': 'Nízká souhláska, čte se jako Č (T na konci).', 'expl_en': 'Low class, initial Č, final T.'},
    'ซ': {'name': 'ซ โซ่ (s sôo)', 'meaning': 'řetěz/chain', 'class': 'low', 'hint': 'Like ช but with an indented loop at the top.', 'expl_cs': 'Nízká souhláska, čte se jako S (T na konci).', 'expl_en': 'Low class, initial S, final T.'},
    'ฌ': {'name': 'ฌ เฌอ (ch choe)', 'meaning': 'strom/tree', 'class': 'low', 'hint': 'Complex, resembling ณ combined with a front loop.', 'expl_cs': 'Zřídkavá nízká souhláska, čte se jako Č.', 'expl_en': 'Rare low class, initial Č, final T.'},
    'ญ': {'name': 'ญ หญิง (y yĭng)', 'meaning': 'žena/woman', 'class': 'low', 'hint': 'Like ฒ\'s front and ฐ\'s bottom combined, but specific shape.', 'expl_cs': 'Čte se jako J na začátku, N na konci.', 'expl_en': 'Initial J, final N.'},
    'ฎ': {'name': 'ฎ ชฎา (d chá-daa)', 'meaning': 'čelenka/headdress', 'class': 'mid', 'hint': 'Loop top left, down with a single pointed bottom loop.', 'expl_cs': 'Střední souhláska, čte se jako D (T na konci).', 'expl_en': 'Mid class, initial D, final T.'},
    'ฏ': {'name': 'ฏ ปฏัก (t bpà-dtàk)', 'meaning': 'oštěp/javelin', 'class': 'mid', 'hint': 'Like ฎ but with a double pointed bottom loop.', 'expl_cs': 'Střední souhláska, čte se jako T.', 'expl_en': 'Mid class, initial T, final T.'},
    'ฐ': {'name': 'ฐ ฐาน (th thăan)', 'meaning': 'podstavec/base', 'class': 'high', 'hint': 'Like จ but with an elaborate base piece underneath.', 'expl_cs': 'Vysoká souhláska, čte se jako TH (T na konci).', 'expl_en': 'High class, initial TH, final T.'},
    'ฑ': {'name': 'ฑ มณโฑ (th mon-thoo)', 'meaning': 'postava z eposu/Montho', 'class': 'low', 'hint': 'Indented head like ฅ, body like ท.', 'expl_cs': 'Nízká souhláska, TH nebo D.', 'expl_en': 'Low class, initial TH/D, final T.'},
    'ฒ': {'name': 'ฒ ผู้เฒ่า (th phûu-thâo)', 'meaning': 'stařec/elder', 'class': 'low', 'hint': 'Head like ต, down and loop at bottom right.', 'expl_cs': 'Nízká souhláska, TH.', 'expl_en': 'Low class, initial TH, final T.'},
    'ณ': {'name': 'ณ เณร (n neen)', 'meaning': 'novic/novice monk', 'class': 'low', 'hint': 'Front loop, body ends with a curled loop at the back.', 'expl_cs': 'Nízká souhláska, N.', 'expl_en': 'Low class, initial N, final N.'},
    'ด': {'name': 'ด เด็ก (d dèk)', 'meaning': 'dítě/child', 'class': 'mid', 'hint': 'Loop inside top, slanting down and curving right.', 'expl_cs': 'Střední souhláska, D (T na konci).', 'expl_en': 'Mid class, initial D, final T.'},
    'ต': {'name': 'ต เต่า (t dtào)', 'meaning': 'želva/turtle', 'class': 'mid', 'hint': 'Like ด but with an indented top curve.', 'expl_cs': 'Střední souhláska, T.', 'expl_en': 'Mid class, initial T, final T.'},
    'ถ': {'name': 'ถ ถุง (th thŭng)', 'meaning': 'pytel/sack', 'class': 'high', 'hint': 'Loop inside bottom, going up like a beak, curving right and down.', 'expl_cs': 'Vysoká souhláska, TH (T na konci).', 'expl_en': 'High class, initial TH, final T.'},
    'ท': {'name': 'ท ทหาร (th thá-hăan)', 'meaning': 'voják/soldier', 'class': 'low', 'hint': 'Loop top left, down, slanting up and curving right.', 'expl_cs': 'Nízká souhláska, naše T na začátku.', 'expl_en': 'Low class, initial T (often romanized as TH), final T.'},
    'ธ': {'name': 'ธ ธง (th thong)', 'meaning': 'vlajka/flag', 'class': 'low', 'hint': 'No loop, starts at top right, down, up and curve right with flag tip.', 'expl_cs': 'Nízká souhláska, TH (T na konci).', 'expl_en': 'Low class, initial TH, final T.'},
    'น': {'name': 'น หนู (n nŭu)', 'meaning': 'myš/mouse', 'class': 'low', 'hint': 'Loop top left, down, up to loop right.', 'expl_cs': 'Nízká souhláska, N.', 'expl_en': 'Low class, initial N, final N.'},
    'บ': {'name': 'บ ใบไม้ (b bai-máai)', 'meaning': 'list/leaf', 'class': 'mid', 'hint': 'Loop outside top, down, right, straight up.', 'expl_cs': 'Střední souhláska, B (P na konci).', 'expl_en': 'Mid class, initial B, final P.'},
    'ป': {'name': 'ป ปลา (p bplaa)', 'meaning': 'ryba/fish', 'class': 'mid', 'hint': 'Like บ but the right tail goes higher.', 'expl_cs': 'Střední souhláska, P.', 'expl_en': 'Mid class, initial P, final P.'},
    'ผ': {'name': 'ผ ผึ้ง (ph phueng)', 'meaning': 'včela/bee', 'class': 'high', 'hint': 'Loop inside, down, zigzag in middle, up.', 'expl_cs': 'Vysoká souhláska, PH.', 'expl_en': 'High class, initial PH.'},
    'ฝ': {'name': 'ฝ ฝา (f fǎa)', 'meaning': 'víko/lid', 'class': 'high', 'hint': 'Like ผ but the right tail goes higher.', 'expl_cs': 'Vysoká souhláska, F.', 'expl_en': 'High class, initial F, final P.'},
    'พ': {'name': 'พ พาน (ph phaan)', 'meaning': 'podnos/tray', 'class': 'low', 'hint': 'Loop outside, down, zigzag reaching top, down, up.', 'expl_cs': 'Nízká souhláska, PH.', 'expl_en': 'Low class, initial PH, final P.'},
    'ฟ': {'name': 'ฟ ฟัน (f fan)', 'meaning': 'zub/teeth', 'class': 'low', 'hint': 'Like พ but the right tail goes higher.', 'expl_cs': 'Nízká souhláska, F.', 'expl_en': 'Low class, initial F, final P.'},
    'ภ': {'name': 'ภ สำเภา (ph sǎm-phao)', 'meaning': 'plachetnice/sailboat', 'class': 'low', 'hint': 'Loop outside bottom, up like beak, curve right and down.', 'expl_cs': 'Nízká souhláska, PH.', 'expl_en': 'Low class, initial PH, final P.'},
    'ม': {'name': 'ม ม้า (m máa)', 'meaning': 'kůň/horse', 'class': 'low', 'hint': 'Loop top left, down, loop forward, straight up.', 'expl_cs': 'Nízká souhláska, M.', 'expl_en': 'Low class, initial M, final M.'},
    'ย': {'name': 'ย ยักษ์ (y yak)', 'meaning': 'obr/giant', 'class': 'low', 'hint': 'Loop top left, zigzags, down, right, straight up.', 'expl_cs': 'Nízká souhláska, J.', 'expl_en': 'Low class, initial J, final J.'},
    'ร': {'name': 'ร เรือ (r ruea)', 'meaning': 'loď/boat', 'class': 'low', 'hint': 'Loop bottom left, up, curve left.', 'expl_cs': 'Nízká souhláska, R (N na konci).', 'expl_en': 'Low class, initial R, final N.'},
    'ล': {'name': 'ล ลิง (l ling)', 'meaning': 'opice/monkey', 'class': 'low', 'hint': 'Loop bottom, up and curve over.', 'expl_cs': 'Nízká souhláska, L (N na konci).', 'expl_en': 'Low class, initial L, final N.'},
    'ว': {'name': 'ว แหวน (w wǎen)', 'meaning': 'prsten/ring', 'class': 'low', 'hint': 'Loop bottom, straight up, curve left.', 'expl_cs': 'Nízká souhláska, V (U na konci).', 'expl_en': 'Low class, initial V, final U.'},
    'ศ': {'name': 'ศ ศาลา (s sǎa-laa)', 'meaning': 'pavilon/pavilion', 'class': 'high', 'hint': 'Like ค but with a small tail going up.', 'expl_cs': 'Vysoká souhláska, S.', 'expl_en': 'High class, initial S, final T.'},
    'ษ': {'name': 'ษ ฤๅษี (s rǔe-sǐi)', 'meaning': 'poustevník/hermit', 'class': 'high', 'hint': 'Like บ but with a stroke in the middle.', 'expl_cs': 'Vysoká souhláska, S.', 'expl_en': 'High class, initial S, final T.'},
    'ส': {'name': 'ส เสือ (s sǔea)', 'meaning': 'tygr/tiger', 'class': 'high', 'hint': 'Like ล but with a tail going up.', 'expl_cs': 'Vysoká souhláska, S.', 'expl_en': 'High class, initial S, final T.'},
    'ห': {'name': 'ห หีบ (h hǐip)', 'meaning': 'truhla/box', 'class': 'high', 'hint': 'Loop top left, down, up to small loop, down.', 'expl_cs': 'Vysoká souhláska, H (nečte se, pokud mění tón).', 'expl_en': 'High class, initial H (silent when modifying tone).'},
    'ฬ': {'name': 'ฬ จุฬา (l jù-laa)', 'meaning': 'drak/kite', 'class': 'low', 'hint': 'Like พ but right tail loops over and down.', 'expl_cs': 'Nízká souhláska, L.', 'expl_en': 'Low class, initial L, final N.'},
    'อ': {'name': 'อ อ่าง (o àang)', 'meaning': 'umyvadlo/basin', 'class': 'mid', 'hint': 'Loop top center, down, right, up, curve left.', 'expl_cs': 'Střední souhláska, tiché jako nosič samohlásky nebo Ó.', 'expl_en': 'Mid class, silent vowel carrier.'},
    'ฮ': {'name': 'ฮ นกฮูก (h nók-hûuk)', 'meaning': 'sova/owl', 'class': 'low', 'hint': 'Like อ but with an extra curl on top.', 'expl_cs': 'Nízká souhláska, H.', 'expl_en': 'Low class, initial H.'}
}

for k in "กขฃคฅฆงจฉชซฌญฎฏฐฑฒณดตถทธนบปผฝพฟภมยรลวศษสหฬอฮ":
    if k not in CONSONANTS_META:
        CONSONANTS_META[k] = {'name': k, 'meaning': '', 'class': 'unknown', 'hint': '', 'expl_cs': '', 'expl_en': ''}

VOWELS_META = {
    'ะ': {'pattern': '◌ะ', 'position': 'suffix', 'length': 'short', 'expl': 'Krátké A na konci / Short A at the end.'},
    'ั': {'pattern': '◌ั◌', 'position': 'above', 'length': 'short', 'expl': 'Krátké A uprostřed slabiky / Short A mid-syllable.'},
    'า': {'pattern': '◌า', 'position': 'suffix', 'length': 'long', 'expl': 'Dlouhé Á / Long Á.'},
    'ิ': {'pattern': '◌ิ', 'position': 'above', 'length': 'short', 'expl': 'Krátké I / Short I.'},
    'ี': {'pattern': '◌ี', 'position': 'above', 'length': 'long', 'expl': 'Dlouhé Í / Long Í.'},
    'ึ': {'pattern': '◌ึ', 'position': 'above', 'length': 'short', 'expl': 'Krátké U / Short U.'},
    'ื': {'pattern': '◌ื', 'position': 'above', 'length': 'long', 'expl': 'Dlouhé Ú / Long Ú.'},
    'ุ': {'pattern': '◌ุ', 'position': 'below', 'length': 'short', 'expl': 'Krátké U / Short U (dolní).'},
    'ู': {'pattern': '◌ู', 'position': 'below', 'length': 'long', 'expl': 'Dlouhé Ú / Long Ú (dolní).'},
    'เะ': {'pattern': 'เ◌ะ', 'position': 'surrounding', 'length': 'short', 'expl': 'Krátké E / Short E.'},
    'เ': {'pattern': 'เ◌', 'position': 'prefix', 'length': 'long', 'expl': 'Dlouhé É / Long É.'},
    'แะ': {'pattern': 'แ◌ะ', 'position': 'surrounding', 'length': 'short', 'expl': 'Krátké E / Short E.'},
    'แ': {'pattern': 'แ◌', 'position': 'prefix', 'length': 'long', 'expl': 'Dlouhé É / Long É.'},
    'โะ': {'pattern': 'โ◌ะ', 'position': 'surrounding', 'length': 'short', 'expl': 'Krátké O / Short O.'},
    'โ': {'pattern': 'โ◌', 'position': 'prefix', 'length': 'long', 'expl': 'Dlouhé Ó / Long Ó.'},
    'เาะ': {'pattern': 'เ◌าะ', 'position': 'surrounding', 'length': 'short', 'expl': 'Krátké O / Short O.'},
    'อ': {'pattern': '◌อ', 'position': 'suffix', 'length': 'long', 'expl': 'Dlouhé Ó / Long Ó jako samohláska.'},
    'ำ': {'pattern': '◌ำ', 'position': 'suffix', 'length': 'short', 'expl': 'AM / AM (spolu s tónem).'},
    'ํ': {'pattern': '◌ํ', 'position': 'above', 'length': 'short', 'expl': 'AM (část) / Part of AM.'},
    'ไ': {'pattern': 'ไ◌', 'position': 'prefix', 'length': 'short', 'expl': 'AJ / AJ (dlouhý ocásek).'},
    'ใ': {'pattern': 'ใ◌', 'position': 'prefix', 'length': 'short', 'expl': 'AJ / AJ (kroužek).'},
    'เา': {'pattern': 'เ◌า', 'position': 'surrounding', 'length': 'short', 'expl': 'AO / AO.'},
    'เียะ': {'pattern': 'เ◌ียะ', 'position': 'surrounding', 'length': 'short', 'expl': 'Krátké IJA / Short IJA.'},
    'เีย': {'pattern': 'เ◌ีย', 'position': 'surrounding', 'length': 'long', 'expl': 'Dlouhé IA / Long IA.'},
    'เือะ': {'pattern': 'เ◌ือะ', 'position': 'surrounding', 'length': 'short', 'expl': 'Krátké UJA / Short UJA.'},
    'เือ': {'pattern': 'เ◌ือ', 'position': 'surrounding', 'length': 'long', 'expl': 'Dlouhé ÚA / Long ÚA.'},
    'ัวะ': {'pattern': '◌ัวะ', 'position': 'surrounding', 'length': 'short', 'expl': 'Krátké UA / Short UA.'},
    'ัว': {'pattern': '◌ัว', 'position': 'surrounding', 'length': 'long', 'expl': 'Dlouhé ÚA / Long ÚA.'},
    'ว': {'pattern': '◌ว◌', 'position': 'surrounding', 'length': 'long', 'expl': 'UA (skryté) / Hidden UA.'},
    'เิ': {'pattern': 'เ◌ิ', 'position': 'surrounding', 'length': 'long', 'expl': 'Ö / Ö.'},
    'เอา': {'pattern': 'เ◌า', 'position': 'surrounding', 'length': 'short', 'expl': 'AO / AO.'},
    'ือ': {'pattern': '◌ือ', 'position': 'surrounding', 'length': 'long', 'expl': 'Ü / Ü (přehlasované U).'}
}

def load_rules():
    with open("spec/rules.json", "r", encoding="utf-8") as f:
        return json.load(f)

def extract_markdown_rules(filepath):
    extracted = []
    if not os.path.exists(filepath):
        return extracted
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Simple bullet point extractor
    lines = content.split('\n')
    for line in lines:
        match = re.match(r'^\s*-\s*\*\*(.*?)\*\*(.*)', line)
        if match:
            rule_name = match.group(1).strip()
            rule_desc = match.group(2).strip().strip(":")
            extracted.append({"rule_name": rule_name, "rule_description": rule_desc})
    return extracted

def load_chapters_word_freq():
    char_freq = Counter()
    chapters_dir = "anki/chapters"
    if not os.path.exists(chapters_dir):
        if os.path.exists("data/train.json"):
            with open("data/train.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                for item in data:
                    for char in item.get("th", ""):
                        char_freq[char] += 1
        return char_freq

    for file in os.listdir(chapters_dir):
        if file.endswith(".json") and "chapter_" in file:
            with open(os.path.join(chapters_dir, file), "r", encoding="utf-8") as f:
                data = json.load(f)
                for word in data.get("words", []):
                    for char in word.get("th", ""):
                        char_freq[char] += 1
    return char_freq

def build_script_curriculum():
    rules = load_rules()
    freq = load_chapters_word_freq()

    consonants_list = []
    for c in rules["initials"]:
        meta = CONSONANTS_META.get(c, {'name': c, 'meaning': '', 'class': 'unknown', 'hint': '', 'expl_cs': '', 'expl_en': ''})
        expl = f"{meta.get('expl_cs', '')} | {meta.get('expl_en', '')}".strip(" |")
        consonant_obj = {
            "char": c,
            "name": meta["name"],
            "meaning": meta["meaning"],
            "class": meta["class"],
            "initial": rules["initials"].get(c, ""),
            "final": rules["finals"].get(c, ""),
            "hint": meta["hint"],
            "explanation": expl,
            "freq": freq[c]
        }
        consonants_list.append(consonant_obj)

    vowels_list = []
    all_v = {**rules["vowels"], **rules["compound_vowels"]}
    for v, val in all_v.items():
        meta = VOWELS_META.get(v, {'pattern': f'◌{v}', 'position': 'unknown', 'length': 'unknown', 'expl': ''})
        vowel_obj = {
            "char": v,
            "pattern": meta["pattern"],
            "position": meta["position"],
            "length": meta["length"],
            "transcription": val,
            "explanation": meta["expl"],
            "freq": freq[v[0]] if v else 0
        }
        vowels_list.append(vowel_obj)

    # Extract structural rules from markdown
    markdown_rules = extract_markdown_rules("spec/transcription_rules.md")
    markdown_rules += extract_markdown_rules("spec/EDGE_CASES.md")

    sorted_cons = sorted(consonants_list, key=lambda x: x["freq"], reverse=True)
    sorted_vowels = sorted(vowels_list, key=lambda x: x["freq"], reverse=True)

    modules = []
    for i in range(1, 81):
        module = {
            "chapter_id": i,
            "consonants": [],
            "vowels": [],
            "rules": []
        }
        modules.append(module)

    # Distribute over the first 40 chapters
    mod_idx = 0
    for c in sorted_cons:
        modules[mod_idx]["consonants"].append(c["char"])
        mod_idx = (mod_idx + 1) % 40

    mod_idx = 0
    for v in sorted_vowels:
        modules[mod_idx]["vowels"].append(v["char"])
        mod_idx = (mod_idx + 1) % 40

    # Distribute rules across chapters
    mod_idx = 0
    for r in markdown_rules:
        modules[mod_idx]["rules"].append(r)
        mod_idx = (mod_idx + 1) % 40

    curriculum = {
        "consonants": consonants_list,
        "vowels": vowels_list,
        "script_modules": modules
    }

    with open("anki/script_curriculum.json", "w", encoding="utf-8") as f:
        json.dump(curriculum, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate script curriculum.")
    args = parser.parse_args()
    build_script_curriculum()
