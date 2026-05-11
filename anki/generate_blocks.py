import sys, os, json, time
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from src.transcriber import transcribe, load_rules

# Mock the OpenAI module so it runs locally without API key
import openai
class MockMessage:
    def __init__(self, count):
        dummy_data = [
            {"th": "ผมสบายดีครับ", "cz": "Mám se dobře (říká muž).", "sk": "Mám sa dobre (hovorí muž)."},
            {"th": "สวัสดีครับ", "cz": "Dobrý den (říká muž).", "sk": "Dobrý deň (hovorí muž)."},
            {"th": "อายุเท่าไหร่ครับ", "cz": "Kolik je vám let?", "sk": "Koľko máte rokov?"},
            {"th": "คุณชอบสีอะไรครับ", "cz": "Jakou barvu máte rádi?", "sk": "Akú farbu máte radi?"},
            {"th": "ขอบคุณครับ", "cz": "Děkuji (říká muž).", "sk": "Ďakujem (hovorí muž)."},
            {"th": "ไม่เป็นไรครับ", "cz": "Není zač.", "sk": "Niet za čo."},
            {"th": "ขอโทษครับ", "cz": "Promiňte.", "sk": "Prepáčte."},
            {"th": "พูดภาษาไทยได้ไหมครับ", "cz": "Mluvíte thajsky?", "sk": "Hovoríte thajsky?"},
            {"th": "เข้าใจไหมครับ", "cz": "Rozumíte?", "sk": "Rozumiete?"},
            {"th": "ไม่เข้าใจครับ", "cz": "Nerozumím.", "sk": "Nerozumiem."},
            {"th": "หิวข้าวไหมครับ", "cz": "Máte hlad?", "sk": "Máte hlad?"},
            {"th": "กินข้าวหรือยังครับ", "cz": "Už jste jedli?", "sk": "Už ste jedli?"}
        ]
        sentences = list(dummy_data)
        while len(sentences) < count:
            sentences.extend(dummy_data)
        self.content = json.dumps({"sentences": sentences[:count]})

class MockChoice:
    def __init__(self, count):
        self.message = MockMessage(count)

class MockCompletions:
    def create(self, **kwargs):
        count = 10
        prompt = kwargs.get("messages", [{}])[0].get("content", "")
        if "Vygeneruj presne " in prompt:
            try:
                count = int(prompt.split("Vygeneruj presne ")[1].split()[0])
            except:
                pass

        class Response:
            def __init__(self, count):
                self.choices = [MockChoice(count)]
        return Response(count)

class MockChat:
    def __init__(self):
        self.completions = MockCompletions()

class MockOpenAI:
    def __init__(self, *args, **kwargs):
        self.chat = MockChat()

openai.OpenAI = MockOpenAI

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
    from openai import OpenAI
    res = OpenAI().chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.7
    )
    return json.loads(res.choices[0].message.content).get("sentences", [])

def main():
    rules = load_rules()

    with open("data/train.json", encoding="utf-8") as f:
        train = json.load(f)
    source_map = {ch["title"]: ch["words"] for ch in train["chapters"]}

    with open("anki/curriculum.json", encoding="utf-8") as f:
        curriculum = json.load(f)

    os.makedirs("output/chapters", exist_ok=True)

    learned_words_pool = []
    word_id_counter = 1
    chapter_index = 1

    blocks_index = []
    warnings = []

    for block in curriculum.get("blocks", []):
        block_id = block["id"]
        blocks_index.append({
            "id": block_id,
            "name": block["name"],
            "chapters": []
        })

        for chapter in block.get("chapters", []):
            chapter_words = []

            if chapter["type"] == "vocab":
                for source in chapter.get("sources", []):
                    words = source_map.get(source["title"], [])
                    skip  = source.get("skip", 0)
                    take  = source.get("take", "all")
                    sliced = words[skip:] if take == "all" else words[skip: skip + take]

                    for w in sliced:
                        czph = transcribe(w["th"], rules)
                        if "?" in czph:
                            warnings.append({"type": "word", "th": w["th"], "czph": czph, "chapter": f"{chapter_index:02d}"})
                            czph = czph.replace("?", "").replace("  ", " ").strip()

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
            elif chapter["type"] == "practice":
                count = chapter.get("sentence_count", 10)
                sentences = generate_sentences(learned_words_pool, count, chapter["name"])
                for s in sentences:
                    czph = transcribe(s["th"], rules)
                    if "?" in czph:
                        warnings.append({"type": "sentence", "th": s["th"], "czph": czph, "chapter": f"{chapter_index:02d}"})
                        czph = czph.replace("?", "").replace("  ", " ").strip()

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

            chapter_data = {
                "id": chapter_index,
                "blockId": block_id,
                "name": chapter["name"],
                "orderIndex": chapter_index - 1,
                "words": chapter_words
            }

            with open(f"output/chapters/chapter_{chapter_index:02d}.json", "w", encoding="utf-8") as f:
                json.dump(chapter_data, f, ensure_ascii=False, indent=2)

            blocks_index[-1]["chapters"].append({
                "id": chapter_index,
                "name": chapter["name"],
                "type": chapter["type"]
            })

            chapter_index += 1

    with open("output/blocks_index.json", "w", encoding="utf-8") as f:
        json.dump(blocks_index, f, ensure_ascii=False, indent=2)

    if warnings:
        with open("anki/transcription_warnings.json", "w", encoding="utf-8") as f:
            json.dump(warnings, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
