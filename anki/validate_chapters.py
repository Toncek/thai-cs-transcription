import glob
import json

errors = []
files = sorted(glob.glob("output/chapters/chapter_*.json"))

for i, path in enumerate(files, start=1):
    with open(path, encoding="utf-8") as f:
        ch = json.load(f)

    ch_id = ch.get("id")

    # 1. Povinné kľúče kapitoly
    for key in ["id", "blockId", "name", "orderIndex", "words"]:
        if key not in ch:
            errors.append(f"[ch {ch_id}] chýba kľúč: {key}")

    # 2. orderIndex = id - 1
    if ch.get("orderIndex") != ch_id - 1:
        errors.append(f"[ch {ch_id}] orderIndex={ch.get('orderIndex')}, má byť {ch_id - 1}")

    # 3. Aspoň 1 položka
    if not ch.get("words"):
        errors.append(f"[ch {ch_id}] prázdne words[]")

    for w in ch.get("words", []):
        wid = w.get("id")

        # 4. Povinné kľúče slova
        for key in ["id", "th", "cz", "sk", "czph", "skph"]:
            if key not in w:
                errors.append(f"[ch {ch_id}] slovo {wid}: chýba {key}")

        # 5. czph == skph
        if w.get("czph") != w.get("skph"):
            errors.append(f"[ch {ch_id}] slovo {wid}: czph != skph")

        # 6. czph nie je prázdne ani neobsahuje "?"
        czph = w.get("czph", "")
        if not czph or "?" in czph:
            errors.append(f"[ch {ch_id}] slovo {wid}: czph problém: '{czph}'")

        # 7. Pre dlhšie thajské texty (vety) musí mať czph medzery
        # Update rule 7 (`len > 6` and space check) to distinguish between actual sentences
        # and long single vocabulary words (like 'คุณศัพท์') by checking if the Czech translation
        # ends with sentence punctuation (e.g., `.`, `?`, `!`)
        cz_translation = w.get("cz", "")
        is_sentence = cz_translation.endswith((".", "?", "!"))
        if is_sentence and " " not in czph and len(w.get("th", "")) > 6:
            errors.append(f"[ch {ch_id}] slovo {wid}: czph '{czph}' nemá medzery (th: {w['th']})")

    # 8. Poradie súborov
    if ch_id != i:
        errors.append(f"Súbor {path}: id={ch_id}, očakávané {i}")

if errors:
    print(f"CHYBY ({len(errors)}):")
    for e in errors:
        print("  ", e)
else:
    print(f"OK — všetkých {len(files)} kapitol prešlo validáciou.")
