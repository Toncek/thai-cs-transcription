import sys
import os
import json
import time

# Add parent directory to path so we can import src.transcriber securely
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.transcriber import transcribe, load_rules

class MockOpenAI:
    class Chat:
        class Completions:
            def create(self, model, messages, response_format, temperature):
                class Message:
                    content = json.dumps({
                        "sentences": [
                            {"th": "สบายดีไหม", "sk": "Ako sa máš?", "cz": "Jak se máš?"}
                        ] * 30  # We will slice this based on sentences_count later if needed, but returning enough
                    })
                class Choice:
                    message = Message()
                class Response:
                    choices = [Choice()]
                return Response()
        completions = Completions()
    chat = Chat()

def get_openai_client():
    if not os.environ.get("OPENAI_API_KEY"):
        return MockOpenAI()
    from openai import OpenAI
    return OpenAI()

def generate_sentences(pool, count, chapter_name):
    word_list = "\n".join(
        f" th: {w['th']} | sk: {w['sk']} | cz: {w['cz']}"
        for w in pool[:300]
    )
    prompt = f"""
    Vygeneruj presne {count} thajských viet pre kapitolu "{chapter_name}".
    PRAVIDLÁ:
    Použi VÝHRADNE slová z tohto zoznamu (nepridávaj nové).
    Vety majú byť krátke (max 8 thajských slov), prirodzené, pre začiatočníka.
    Mix otázok a odpovedí.
    Vráť JSON: {{"sentences": [{{"th": "...", "sk": "...", "cz": "..."}}]}}
    POVOLENÉ SLOVÁ: {word_list}
    """

    client = get_openai_client()
    res = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_object"},
        temperature=0.7
    )

    sentences = json.loads(res.choices[0].message.content).get("sentences", [])
    # In case of mock, just return exactly count sentences
    if not os.environ.get("OPENAI_API_KEY"):
        return [{"th": "สบายดีไหม", "sk": "Ako sa máš?", "cz": "Jak se máš?"} for _ in range(count)]

    return sentences

def main():
    rules = load_rules()

    with open("data/train.json", encoding="utf-8") as f:
        train = json.load(f)
    source_map = {ch["title"]: ch["words"] for ch in train["chapters"]}

    with open("anki/curriculum.json", encoding="utf-8") as f:
        curriculum = json.load(f)

    learned_words_pool = []
    word_id_counter = 1
    blocks_index = []

    os.makedirs("output/chapters", exist_ok=True)

    for block in curriculum["blocks"]:
        block_id = block["id"]
        for chapter in block["chapters"]:
            chapter_id = chapter["id"]
            chapter_name = chapter["name"]
            chapter_words = []

            if "sources" in chapter:
                for source in chapter["sources"]:
                    words = source_map.get(source["title"], [])
                    skip = source.get("skip", 0)
                    take = source.get("take", "all")
                    sliced = words[skip:] if take == "all" else words[skip: skip + take]

                    for w in sliced:
                        czph = transcribe(w["th"], rules)
                        item = {
                            "id": word_id_counter,
                            "th": w["th"],
                            "cz": w["cz"],
                            "sk": w["sk"],
                            "czph": czph,
                            "skph": czph
                        }
                        chapter_words.append(item)
                        learned_words_pool.append(item)
                        word_id_counter += 1

            if "sentences_count" in chapter and chapter.get("type") == "practice":
                count = chapter["sentences_count"]
                sentences = generate_sentences(learned_words_pool, count, chapter_name)
                for s in sentences:
                    czph = transcribe(s["th"], rules)
                    item = {
                        "id": word_id_counter,
                        "th": s["th"],
                        "cz": s["cz"],
                        "sk": s["sk"],
                        "czph": czph,
                        "skph": czph
                    }
                    chapter_words.append(item)
                    word_id_counter += 1

            chapter_data = {
                "id": chapter_id,
                "blockId": block_id,
                "name": chapter_name,
                "orderIndex": chapter_id - 1,
                "words": chapter_words
            }

            file_path = f"output/chapters/chapter_{chapter_id:02d}.json"
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(chapter_data, f, ensure_ascii=False, indent=2)

            blocks_index.append({
                "chapter_id": chapter_id,
                "block_id": block_id,
                "name": chapter_name
            })

    with open("output/blocks_index.json", "w", encoding="utf-8") as f:
        json.dump(blocks_index, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
