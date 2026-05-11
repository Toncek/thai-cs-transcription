import sys
import os
import json
import urllib.request
import urllib.error

# Add parent directory to path so we can import src.transcriber
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.transcriber import transcribe, load_rules

class MockOpenAI:
    def chat_completions_create(self, messages, temperature=0.7):
        prompt = messages[-1]["content"]
        if "Vygeneruj presne" in prompt:
            # Mock sentences generation
            return {
                "choices": [{
                    "message": {
                        "content": json.dumps({
                            "sentences": [
                                {"th": "นี่คือประโยคทดสอบ", "sk": "Toto je testovacia veta.", "cz": "Toto je testovací věta."}
                            ]
                        })
                    }
                }]
            }
        elif "Otestuj a skontroluj" in prompt:
            # Mock validation/correction
            # Extract chapter_name and raw_words from prompt simply to return them back
            try:
                name_start = prompt.find("Názov: ") + 7
                name_end = prompt.find("\nSlová: ")
                chapter_name = prompt[name_start:name_end]
                words_str = prompt[name_end + 8:]
                words = json.loads(words_str)
                return {
                    "choices": [{
                        "message": {
                            "content": json.dumps({
                                "name": chapter_name,
                                "words": words
                            })
                        }
                    }]
                }
            except Exception as e:
                return {
                    "choices": [{
                        "message": {
                            "content": json.dumps({
                                "name": "Mocked Chapter",
                                "words": [{"th": "ทดสอบ", "sk": "test", "cz": "test"}]
                            })
                        }
                    }]
                }
        return {"choices": [{"message": {"content": "{}"}}]}

def call_openai_api(prompt, temperature=0.7):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print("Warning: OPENAI_API_KEY not found. Using MockOpenAI.")
        mock = MockOpenAI()
        response = mock.chat_completions_create([{"role": "user", "content": prompt}], temperature=temperature)
        content = response["choices"][0]["message"]["content"]
        # Remove Markdown formatting if present
        if content.startswith("```json"):
            content = content[7:-3].strip()
        elif content.startswith("```"):
            content = content[3:-3].strip()
        return json.loads(content)

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    data = {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "response_format": {"type": "json_object"}
    }

    try:
        req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers=headers)
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
            content = result["choices"][0]["message"]["content"]
            return json.loads(content)
    except Exception as e:
        print(f"Error calling OpenAI API: {e}")
        # Fallback to mock on error
        mock = MockOpenAI()
        response = mock.chat_completions_create([{"role": "user", "content": prompt}], temperature=temperature)
        return json.loads(response["choices"][0]["message"]["content"])


def main():
    # Load rules for local transcription
    rules = load_rules()

    # Load data
    with open("data/train.json", "r", encoding="utf-8") as f:
        train_data = json.load(f)

    with open("anki/curriculum.json", "r", encoding="utf-8") as f:
        curriculum = json.load(f)

    # Prepare dictionary from train.json
    source_map = {}
    for chapter in train_data.get("chapters", []):
        title = chapter.get("title")
        if title:
            source_map[title] = chapter.get("words", [])

    learned_words_pool = []
    word_id_counter = 1

    # Setup output directories
    os.makedirs("output/chapters", exist_ok=True)

    blocks_index = []

    for block in curriculum.get("blocks", []):
        block_id = block["id"]
        block_name = block["name"]

        block_info = {
            "id": block_id,
            "name": block_name,
            "chapters": []
        }

        for chapter in block.get("chapters", []):
            chapter_id = chapter["id"]
            chapter_name = chapter["name"]
            chapter_type = chapter.get("type", "vocab")
            sentences_count = chapter.get("sentences_count", 0)

            raw_chapter_words = []

            # Process sources
            for source in chapter.get("sources", []):
                src_title = source.get("title")
                take = source.get("take")
                skip = source.get("skip", 0)

                if src_title in source_map:
                    words = source_map[src_title]
                    if take == "all":
                        selected_words = words[skip:]
                    else:
                        take_val = int(take)
                        selected_words = words[skip:skip+take_val]

                    # Convert to required format without czph/skph yet
                    for w in selected_words:
                        raw_chapter_words.append({
                            "th": w["th"],
                            "sk": w["sk"],
                            "cz": w["cz"]
                        })

            # Sentence Generation
            if sentences_count > 0:
                # Prepare words list for prompt
                pool_texts = [w["th"] for w in learned_words_pool] + [w["th"] for w in raw_chapter_words]
                # Filter out long texts (sentences) to just pass vocabulary
                vocab_pool = list(set([t for t in pool_texts if len(t) < 30]))
                word_list = ", ".join(vocab_pool)

                prompt_gen = f"""
Vygeneruj presne {sentences_count} thajských viet pre kapitolu "{chapter_name}".
PRAVIDLÁ: Použi VÝHRADNE slová z tohto zoznamu (nepridávaj nové). Vety majú byť krátke (max 8 thajských slov), prirodzené, pre začiatočníka. Mix otázok a odpovedí. Vety ešte predtym neboli v žiadnej inej kapitole
Vráť JSON: {{"sentences": [{{"th": "...", "sk": "...", "cz": "..."}}]}}
POVOLENÉ SLOVÁ: {word_list}
"""
                gen_result = call_openai_api(prompt_gen, temperature=0.7)
                sentences = gen_result.get("sentences", [])

                for s in sentences:
                    # ensure sentences use exactly the generated keys
                    raw_chapter_words.append({
                        "th": s.get("th", ""),
                        "sk": s.get("sk", ""),
                        "cz": s.get("cz", "")
                    })

            # Validation and Correction
            prompt_val = f"""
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
            val_result = call_openai_api(prompt_val, temperature=0.2)

            corrected_name = val_result.get("name", chapter_name)
            corrected_words = val_result.get("words", raw_chapter_words)

            # Phonetic Transcription and Final Saving
            final_words = []
            for w in corrected_words:
                th_text = w.get("th", "")
                czph = transcribe(th_text, rules)
                # Apply post-processing if needed, handle identical skph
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

            # Build Chapter JSON
            chapter_output = {
                "id": chapter_id,
                "blockId": block_id,
                "name": corrected_name,
                "orderIndex": chapter_id - 1,
                "words": final_words
            }

            # Save Chapter file
            chap_filename = f"output/chapters/chapter_{chapter_id:02d}.json"
            with open(chap_filename, "w", encoding="utf-8") as f:
                json.dump(chapter_output, f, ensure_ascii=False, indent=2)

            block_info["chapters"].append({
                "id": chapter_id,
                "name": corrected_name,
                "file": f"chapter_{chapter_id:02d}.json"
            })

            print(f"Generated chapter {chapter_id}: {corrected_name} with {len(final_words)} words.")

        blocks_index.append(block_info)

    # Save Blocks Index
    with open("output/blocks_index.json", "w", encoding="utf-8") as f:
        json.dump({"blocks": blocks_index}, f, ensure_ascii=False, indent=2)

    print(f"Blocks index saved. Total words processed: {word_id_counter - 1}")

if __name__ == "__main__":
    main()
