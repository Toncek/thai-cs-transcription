import json
import os
import sys
import random

# Add parent directory to path so we can import src.transcriber
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.transcriber import transcribe, load_rules

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

class RealOpenAIClient:
    def __init__(self, api_key):
        self.client = OpenAI(api_key=api_key)
        self.model = "gpt-4o-mini"

    def generate_sentences(self, count, chapter_name, word_list, history_str):
        prompt = f"""
Vygeneruj presne {count} thajských viet pre kapitolu s názvom "{chapter_name}".
PRAVIDLÁ:
1. Téma: Vety musia tematicky úzko súvisieť s názvom kapitoly. Musia odrážať to, o čom kapitola je.
2. Povolené slová: Použi VÝHRADNE slová z tohto zoznamu (nepridávaj nové thajské slová!):
{word_list}
3. Unikátnosť: Vety musia byť úplne nové. Tu sú vety, ktoré si vygeneroval v predošlých kapitolách, NESMIEŠ ICH POUŽIŤ ANI DUPLIKOVAŤ:
{history_str}
4. Štruktúra: Vety majú byť krátke (max 8 thajských slov), prirodzené, pre začiatočníka. Mix otázok a odpovedí.

Vráť JSON v presne tomto tvare: {{"sentences": [{{"th": "...", "sk": "...", "cz": "..."}}]}}
"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant that generates Thai practice sentences formatted as JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.7
        )
        return json.loads(response.choices[0].message.content)

    def validate_and_fix(self, chapter_name, raw_words):
        prompt = f"""
Otestuj a skontroluj nasledujúci názov kapitoly a zoznam slovíčok/viet.
Over, či:
1. Názov kapitoly naozaj dáva zmysel a neobsahuje chyby.
2. Všetky slová vo vetách v CZ (čeština), SK (slovenčina) a TH (thajčina) naozaj existujú, sú prirodzené a neobsahujú gramatické chyby ani preklepy.

Ak nájdeš akúkoľvek chybu, rovno ju OPRAV. Nemeň štruktúru, iba uprav textové hodnoty.
Vráť JSON v presne tomto tvare:
{{
  "name": "opravený názov kapitoly",
  "words": [{{"th": "opravené TH", "sk": "opravené SK", "cz": "opravené CZ"}}]
}}

Dáta na kontrolu:
Názov: {chapter_name}
Slová: {json.dumps(raw_words, ensure_ascii=False)}
"""
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are a helpful assistant that validates and fixes vocabulary datasets formatted as JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.2
        )
        return json.loads(response.choices[0].message.content)

class MockOpenAI:
    def __init__(self):
        pass

    def generate_sentences(self, count, chapter_name, word_list, history_str):
        sentences = []
        # Exclude multi-word sentences to prevent nested mock generation
        words = [w.strip() for w in word_list.split(",") if w.strip() and w.strip() != "žiadne" and " " not in w.strip()]

        for i in range(count):
            if words:
                chosen_word = random.choice(words)
                th_sentence = f"ผมชอบ {chosen_word} มากครับ"
                cz_sentence = f"Mám velmi rád {chosen_word}."
                sk_sentence = f"Mám veľmi rád {chosen_word}."
            else:
                th_sentence = "ผมสบายดีครับ"
                cz_sentence = "Mám se dobře (říká muž)."
                sk_sentence = "Mám sa dobre (hovorí muž)."

            sentences.append({
                "th": th_sentence,
                "sk": sk_sentence,
                "cz": cz_sentence
            })
        return {"sentences": sentences}

    def validate_and_fix(self, chapter_name, raw_words):
        # Just return the input as "fixed"
        return {
            "name": chapter_name,
            "words": raw_words
        }

def get_words_from_sources(source_map, sources):
    words = []
    if not sources:
        return words

    for src in sources:
        title = src.get("title")
        if title in source_map:
            source_words = source_map[title]

            skip = src.get("skip", 0)
            take = src.get("take", "all")

            if take == "all":
                words.extend(source_words[skip:])
            else:
                words.extend(source_words[skip:skip+take])
    return words

def main():
    # Load data
    try:
        with open("data/train.json", "r", encoding="utf-8") as f:
            train_data = json.load(f)
    except FileNotFoundError:
        print("data/train.json not found.")
        return

    try:
        with open("anki/curriculum.json", "r", encoding="utf-8") as f:
            curriculum_data = json.load(f)
    except FileNotFoundError:
        print("anki/curriculum.json not found.")
        return

    # Prepare source dictionary mapping chapter title to its words
    source_map = {}
    for chapter in train_data.get("chapters", []):
        source_map[chapter["title"]] = chapter["words"]

    rules = load_rules()

    api_key = os.environ.get("OPENAI_API_KEY")
    if api_key and OpenAI:
        llm = RealOpenAIClient(api_key)
        print("Using REAL OpenAI client.")
    else:
        llm = MockOpenAI()
        print("Using MOCK OpenAI client (no API key found or package not installed).")

    learned_words_pool = []
    used_sentences_th = []
    word_id_counter = 1

    os.makedirs("output/chapters", exist_ok=True)

    blocks_index = []

    for block in curriculum_data.get("blocks", []):
        block_id = block.get("id")
        block_name = block.get("name")

        block_info = {
            "id": block_id,
            "name": block_name,
            "chapters": []
        }

        for chapter in block.get("chapters", []):
            chapter_id = chapter.get("id")
            chapter_name = chapter.get("name")
            chapter_type = chapter.get("type")
            sources = chapter.get("sources", [])
            sentences_count = chapter.get("sentences_count", 0)

            # Gather raw words
            raw_chapter_words = get_words_from_sources(source_map, sources)

            # Remove existing czph and skph for raw words to be strictly regenerated
            cleaned_raw_words = []
            for w in raw_chapter_words:
                cleaned_word = {
                    "th": w.get("th", ""),
                    "sk": w.get("sk", ""),
                    "cz": w.get("cz", "")
                }
                cleaned_raw_words.append(cleaned_word)
            raw_chapter_words = cleaned_raw_words

            # Generate sentences if needed
            if sentences_count > 0:
                history_str = "\n".join(used_sentences_th) if used_sentences_th else "Zatiaľ žiadne vety."
                # Take up to 300 words from learned words pool
                pool_words = [w["th"] for w in learned_words_pool[:300]]
                word_list = ", ".join(pool_words) if pool_words else "žiadne"

                # Prompt generation (mocked)
                llm_response = llm.generate_sentences(sentences_count, chapter_name, word_list, history_str)
                generated_sentences = llm_response.get("sentences", [])

                for s in generated_sentences:
                    raw_chapter_words.append(s)
                    used_sentences_th.append(s["th"])

            # Validate and fix via LLM
            validation_response = llm.validate_and_fix(chapter_name, raw_chapter_words)
            fixed_chapter_name = validation_response.get("name", chapter_name)
            fixed_words = validation_response.get("words", raw_chapter_words)

            # Generate phonetics and assign IDs
            final_words = []
            for fw in fixed_words:
                th_text = fw.get("th", "")
                czph = transcribe(th_text, rules)

                final_word = {
                    "id": word_id_counter,
                    "th": th_text,
                    "cz": fw.get("cz", ""),
                    "sk": fw.get("sk", ""),
                    "czph": czph,
                    "skph": czph
                }
                final_words.append(final_word)
                learned_words_pool.append(final_word)
                word_id_counter += 1

            # Prepare final chapter JSON
            chapter_output = {
                "id": chapter_id,
                "blockId": block_id,
                "name": fixed_chapter_name,
                "orderIndex": chapter_id - 1,
                "words": final_words
            }

            # Save chapter JSON
            chapter_filename = f"output/chapters/chapter_{chapter_id:02d}.json"
            with open(chapter_filename, "w", encoding="utf-8") as f:
                json.dump(chapter_output, f, ensure_ascii=False, indent=2)

            block_info["chapters"].append({
                "id": chapter_id,
                "name": fixed_chapter_name,
                "type": chapter_type
            })

        blocks_index.append(block_info)

    # Save blocks index
    with open("output/blocks_index.json", "w", encoding="utf-8") as f:
        json.dump(blocks_index, f, ensure_ascii=False, indent=2)

    print("Generation complete. Files saved in output/chapters/ and output/blocks_index.json")

if __name__ == "__main__":
    main()
