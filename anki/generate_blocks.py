import sys, os, json, time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.transcriber import transcribe, load_rules

rules = load_rules()

with open("data/train.json", encoding="utf-8") as f:
    train = json.load(f)
source_map = {ch["title"]: ch["words"] for ch in train["chapters"]}

with open("anki/curriculum.json", encoding="utf-8") as f:
    curriculum = json.load(f)

learned_words_pool = []
word_id_counter = 1

def generate_sentences(pool, count, chapter_name):
    word_list = "\n".join(
        f"  th: {w['th']}  |  sk: {w['sk']}  |  cz: {w['cz']}"
        for w in pool[:300]
    )
    prompt = f"""
Vygeneruj presne {count} thajských viet pre kapitolu "{chapter_name}".
PRAVIDLÁ:
- Použi VÝHRADNE slová z tohto zoznamu (nepridávaj nové).
- Vety majú byť krátke (max 8 thajských slov), prirodzené, pre začiatočníka.
- Mix otázok a odpovedí.
- Vráť JSON: {{"sentences": [{{"th": "...", "sk": "...", "cz": "..."}}]}}

POVOLENÉ SLOVÁ:
{word_list}
"""
    if not os.environ.get("OPENAI_API_KEY"):
        # Mock pre prostredie bez API kľúča
        sentences = []
        for i in range(count):
            sentences.append({"th": "สวัสดี ผม สบาย ดี ครับ", "sk": "Ahoj, mám sa dobre.", "cz": "Ahoj, mám se dobře."})
        return sentences

    from openai import OpenAI
    res = OpenAI().chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.7
    )
    return json.loads(res.choices.message.content).get("sentences", [])

blocks_index = {
    "metadata": curriculum.get("metadata", {}),
    "blocks": []
}

os.makedirs("output/chapters", exist_ok=True)

for block in curriculum["blocks"]:
    block_id = block["id"]
    block_info = {
        "id": block_id,
        "name": block["name"],
        "chapters": []
    }

    for chapter in block["chapters"]:
        ch_id = chapter["id"]
        ch_type = chapter.get("type", "vocab")
        ch_name = chapter["name"]

        chapter_words = []

        if ch_type == "vocab":
            for source in chapter.get("sources", []):
                words = source_map.get(source["title"], [])
                skip  = source.get("skip", 0)
                take  = source.get("take", "all")
                sliced = words[skip:] if take == "all" else words[skip: skip + take]

                for w in sliced:
                    czph = transcribe(w["th"], rules)
                    item = {
                        "id":   word_id_counter,
                        "th":   w["th"],
                        "cz":   w["cz"],
                        "sk":   w["sk"],
                        "czph": czph,
                        "skph": czph
                    }
                    chapter_words.append(item)
                    learned_words_pool.append(item)
                    word_id_counter += 1

        if "sentence_count" in chapter:
            count = chapter["sentence_count"]
            sentences = generate_sentences(learned_words_pool, count, ch_name)
            for s in sentences:
                czph = transcribe(s["th"], rules)
                item = {
                    "id":   word_id_counter,
                    "th":   s["th"],
                    "cz":   s["cz"],
                    "sk":   s["sk"],
                    "czph": czph,
                    "skph": czph
                }
                chapter_words.append(item)
                word_id_counter += 1

        # Save chapter
        chapter_output = {
            "id": ch_id,
            "blockId": block_id,
            "name": ch_name,
            "orderIndex": ch_id - 1,
            "words": chapter_words
        }

        with open(f"output/chapters/chapter_{ch_id:02d}.json", "w", encoding="utf-8") as f:
            json.dump(chapter_output, f, ensure_ascii=False, indent=2)

        block_info["chapters"].append({
            "id": ch_id,
            "type": ch_type,
            "name": ch_name
        })

    blocks_index["blocks"].append(block_info)

with open("output/blocks_index.json", "w", encoding="utf-8") as f:
    json.dump(blocks_index, f, ensure_ascii=False, indent=2)
