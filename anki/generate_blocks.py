import json
import os
import sys
from pathlib import Path
import urllib.request
import urllib.error

# Add parent directory to path so we can import src.transcriber
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
try:
    from src.transcriber import transcribe, load_rules
except ImportError:
    pass # tests might mock this differently, but let's assume it works

def call_openai_api(prompt, model="gpt-4o-mini", temperature=0.7):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OPENAI_API_KEY environment variable is missing. Cannot generate production content.")

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    data = {
        "model": model,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [{"role": "user", "content": prompt}]
    }

    req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            return result["choices"][0]["message"]["content"]
    except Exception as e:
        raise RuntimeError(f"Error calling OpenAI API: {e}")
def main():
    # 1. Inicializácia a načítanie dát
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    train_path = os.path.join(data_dir, "train.json")
    with open(train_path, "r", encoding="utf-8") as f:
        train_data = json.load(f)

    source_map = {}
    for chapter in train_data.get("chapters", []):
        source_map[chapter["title"]] = chapter["words"]

    curriculum_path = os.path.join(os.path.dirname(__file__), "curriculum.json")
    with open(curriculum_path, "r", encoding="utf-8") as f:
        curriculum = json.load(f)

    learned_words_pool = []
    word_id_counter = 1

    rules = load_rules()

    os.makedirs("output/chapters", exist_ok=True)
    blocks_index = []

    # 2. Spracovanie kapitol
    for block in curriculum.get("blocks", []):
        block_id = block["id"]
        block_info = {
            "id": block_id,
            "name": block["name"],
            "chapters": []
        }

        for chapter in block.get("chapters", []):
            chapter_id = chapter["id"]
            chapter_name = chapter["name"]

            raw_chapter_words = []

            # Zbieranie zdrojových slov
            for source in chapter.get("sources", []):
                src_title = source["title"]
                if src_title not in source_map:
                    if src_title != "skip": # Only log warning if it's not a dummy 'skip' action
                        print(f"Warning: Source '{src_title}' not found in train.json")
                    continue

                src_words = source_map[src_title]
                take = source.get("take", "all")
                skip = source.get("skip", 0)

                if take == "all":
                    words_to_add = src_words[skip:]
                else:
                    words_to_add = src_words[skip:skip + int(take)]

                for w in words_to_add:
                    raw_chapter_words.append({
                        "th": w.get("th", ""),
                        "sk": w.get("sk", ""),
                        "cz": w.get("cz", "")
                    })

            # 3. Generovanie viet (ak je definované)
            sentences_count = chapter.get("sentences_count", 0)
            if sentences_count > 0:
                pool_to_use = learned_words_pool[:300]
                word_list = [w["th"] for w in pool_to_use] if pool_to_use else [w["th"] for w in raw_chapter_words]

                prompt = f"""
Vygeneruj presne {sentences_count} thajských viet pre kapitolu "{chapter_name}".
PRAVIDLÁ: Použi VÝHRADNE slová z tohto zoznamu (nepridávaj nové). Vety majú byť krátke (max 8 thajských slov), prirodzené, pre začiatočníka. Mix otázok a odpovedí.
Vráť JSON: {{"sentences": [{{"th": "...", "sk": "...", "cz": "..."}}]}}
POVOLENÉ SLOVÁ: {word_list}
"""
                llm_response = call_openai_api(prompt, temperature=0.7)
                try:
                    res_json = json.loads(llm_response)
                    sentences = res_json.get("sentences", [])
                    for s in sentences:
                        raw_chapter_words.append({
                            "th": s.get("th", ""),
                            "sk": s.get("sk", ""),
                            "cz": s.get("cz", "")
                        })
                except json.JSONDecodeError:
                    print(f"Failed to decode LLM response for sentences in chapter {chapter_id}")

            # 4. KONTROLA A OPRAVA
            prompt_validation = f"""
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
Slová: {json.dumps(raw_chapter_words, ensure_ascii=False)}
"""
            validation_response = call_openai_api(prompt_validation, temperature=0.2)
            try:
                val_json = json.loads(validation_response)
                fixed_name = val_json.get("name", chapter_name)
                fixed_words = val_json.get("words", raw_chapter_words)
            except json.JSONDecodeError:
                print(f"Failed to decode validation response in chapter {chapter_id}")
                fixed_name = chapter_name
                fixed_words = raw_chapter_words

            # 5. Fonetický prepis a finálne uloženie
            final_words = []
            for w in fixed_words:
                th_text = w.get("th", "")
                czph = transcribe(th_text, rules)

                final_word = {
                    "id": word_id_counter,
                    "th": th_text,
                    "cz": w.get("cz", ""),
                    "sk": w.get("sk", ""),
                    "czph": czph,
                    "skph": czph
                }

                final_words.append(final_word)
                learned_words_pool.append(final_word)
                word_id_counter += 1

            chapter_output = {
                "id": chapter_id,
                "blockId": block_id,
                "name": fixed_name,
                "orderIndex": chapter_id - 1,
                "words": final_words
            }

            chapter_filename = f"output/chapters/chapter_{chapter_id:02d}.json"
            with open(chapter_filename, "w", encoding="utf-8") as f:
                json.dump(chapter_output, f, ensure_ascii=False, indent=2)

            block_info["chapters"].append({
                "id": chapter_id,
                "name": fixed_name,
                "file": f"chapter_{chapter_id:02d}.json",
                "wordCount": len(final_words)
            })

            print(f"Saved Chapter {chapter_id}: {fixed_name} with {len(final_words)} words.")

        blocks_index.append(block_info)

    with open("output/blocks_index.json", "w", encoding="utf-8") as f:
        json.dump(blocks_index, f, ensure_ascii=False, indent=2)

    print("All blocks generated successfully.")
    print("\nIMPORTANT: Please run `anki/validate_chapters.py` to verify the integrity of the generated files.")

if __name__ == "__main__":
    main()
