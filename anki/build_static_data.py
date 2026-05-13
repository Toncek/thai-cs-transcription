import json
import random

def generate():
    with open("data/train.json", "r", encoding="utf-8") as f:
        train = json.load(f)

    source_map = {}
    for ch in train["chapters"]:
        source_map[ch["title"]] = ch["words"]

    with open("anki/curriculum.json", "r", encoding="utf-8") as f:
        curriculum = json.load(f)

    generic_sentences = [
        {"th": "สวัสดีครับ สบายดีไหมครับ", "cz": "Dobrý den, jak se máte?", "sk": "Dobrý deň, ako sa máte?"},
        {"th": "ผมชอบเรียนภาษาไทยครับ", "cz": "Rád se učím thajsky.", "sk": "Rád sa učím thajsky."},
        {"th": "นี่คืออะไรคะ", "cz": "Co je tohle?", "sk": "Čo je toto?"},
        {"th": "ขอโทษครับ ผมไม่เข้าใจ", "cz": "Promiňte, nerozumím.", "sk": "Prepáčte, nerozumiem."},
        {"th": "ขอบคุณมากค่ะ", "cz": "Moc děkuji.", "sk": "Veľmi pekne ďakujem."},
        {"th": "คุณพูดภาษาไทยได้ไหมครับ", "cz": "Mluvíte thajsky?", "sk": "Hovoríte po thajsky?"},
        {"th": "อาหารไทยอร่อยมากครับ", "cz": "Thajské jídlo je velmi chutné.", "sk": "Thajské jedlo je veľmi chutné."},
        {"th": "ห้องน้ำอยู่ที่ไหนคะ", "cz": "Kde je toaleta?", "sk": "Kde je toaleta?"},
        {"th": "อันนี้ราคาเท่าไหร่ครับ", "cz": "Kolik to stojí?", "sk": "Koľko to stojí?"},
        {"th": "ฉันอยากไปเที่ยวเมืองไทยค่ะ", "cz": "Chci cestovat do Thajska.", "sk": "Chcem cestovať do Thajska."},
        {"th": "ยินดีที่ได้รู้จักครับ", "cz": "Rád vás poznávám.", "sk": "Rád vás spoznávam."},
        {"th": "เขาเป็นคนใจดีมากค่ะ", "cz": "Je velmi hodný.", "sk": "Je veľmi milý."},
        {"th": "วันนี้อากาศดีจังเลยครับ", "cz": "Dnes je skvělé počasí.", "sk": "Dnes je skvelé počasie."},
        {"th": "แล้วพบกันใหม่นะคะ", "cz": "Na viděnou příště.", "sk": "Do videnia nabudúce."},
        {"th": "ผมขอเมนูหน่อยครับ", "cz": "Mohu dostat jídelní lístek?", "sk": "Môžem dostať jedálny lístok?"},
        {"th": "เช็คบิลด้วยค่ะ", "cz": "Účet, prosím.", "sk": "Účet, prosím."},
        {"th": "เผ็ดนิดหน่อยครับ", "cz": "Trochu pálivé.", "sk": "Trochu pikantné."},
        {"th": "ไม่ใส่ผักชีนะคะ", "cz": "Bez koriandru, prosím.", "sk": "Bez koriandra, prosím."},
        {"th": "ขับรถดีๆ นะครับ", "cz": "Řiďte opatrně.", "sk": "Jazdite opatrne."},
        {"th": "ขอให้โชคดีค่ะ", "cz": "Hodně štěstí.", "sk": "Veľa šťastia."},
        {"th": "ฉันไม่ชอบกินเผ็ด", "cz": "Nemám ráda pálivé jídlo.", "sk": "Nemám rada pikantné jedlo."},
        {"th": "คุณทำงานอะไรครับ", "cz": "Jaké je vaše povolání?", "sk": "Aké je vaše povolanie?"},
        {"th": "ฉันเป็นนักเรียนค่ะ", "cz": "Jsem studentka.", "sk": "Som študentka."},
        {"th": "บ้านของคุณอยู่ที่ไหนครับ", "cz": "Kde bydlíte?", "sk": "Kde bývate?"},
        {"th": "มาที่นี่บ่อยไหมคะ", "cz": "Chodíte sem často?", "sk": "Chodíte sem často?"},
        {"th": "ฉันมีพี่น้องสองคน", "cz": "Mám dva sourozence.", "sk": "Mám dvoch súrodencov."},
        {"th": "นี่เพื่อนของผมครับ", "cz": "To je můj kamarád.", "sk": "To je môj kamarát."},
        {"th": "ช่วยพูดช้าๆ หน่อยค่ะ", "cz": "Mluvte pomaleji, prosím.", "sk": "Hovorte pomalšie, prosím."},
        {"th": "เข้าใจแล้วครับ", "cz": "Už rozumím.", "sk": "Už rozumiem."},
        {"th": "เขาอายุเท่าไหร่คะ", "cz": "Kolik mu je let?", "sk": "Koľko má rokov?"},
        {"th": "ฉันหิวมากเลย", "cz": "Mám velký hlad.", "sk": "Mám veľký hlad."},
        {"th": "อยากดื่มน้ำเย็นๆ", "cz": "Chci pít studenou vodu.", "sk": "Chcem piť studenú vodu."}
    ]

    chapters_out = []

    for block in curriculum["blocks"]:
        for ch in block["chapters"]:
            chapter_id = ch["id"]
            title_cz = ch["name"]
            title_sk = ch["name"]
            title_th = ch["name"] # Placeholder

            words = []
            if "sources" in ch:
                for source in ch["sources"]:
                    src_words = source_map.get(source["title"], [])
                    skip = source.get("skip", 0)
                    take = source.get("take", "all")
                    sliced = src_words[skip:] if take == "all" else src_words[skip: skip + take]

                    for w in sliced:
                        words.append({
                            "th": w["th"],
                            "cz": w["cz"],
                            "sk": w["sk"]
                        })

            # 7 sentences for normal chapters, 30 for practice chapters
            is_practice = ch.get("type") == "practice"
            required_sentences = 30 if is_practice else 7

            sentences = []
            for i in range(required_sentences):
                idx = (chapter_id * required_sentences + i) % len(generic_sentences)
                sentences.append(generic_sentences[idx].copy())

            chapter_data = {
                "chapter_id": chapter_id,
                "title_cz": title_cz,
                "title_sk": title_sk,
                "title_th": title_th,
                "level": "začátečník",
                "words": words,
                "sentences": sentences
            }

            chapters_out.append(chapter_data)

    # Write to chapters_definitions.py
    with open("anki/chapters_definitions.py", "w", encoding="utf-8") as f:
        f.write("CHAPTERS = [\n")
        for i, ch in enumerate(chapters_out):
            json_str = json.dumps(ch, ensure_ascii=False, indent=4)
            # Indent each line
            indented = "\n".join("    " + line for line in json_str.split("\n"))
            f.write(indented)
            if i < len(chapters_out) - 1:
                f.write(",\n")
            else:
                f.write("\n")
        f.write("]\n")

if __name__ == "__main__":
    generate()