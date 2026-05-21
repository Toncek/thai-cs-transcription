import json
import os
import sys

# Add src to pythonpath
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), ".")))

from src.transcriber import transcribe, load_rules, parse_syllables, load_lookup

def get_method_used(thai_word, rules, lookup):
    if thai_word in lookup:
        return "lookup"
    if "exceptions" in rules and thai_word in rules["exceptions"]:
        return "lookup (exception)"
    return "rules"

import argparse

def main(input_path, output_path):
    with open(input_path, "r", encoding="utf-8") as f:
        test_words = json.load(f)

    rules = load_rules()
    lookup = load_lookup()

    results = []

    for item in test_words:
        word = item["thai"]
        method = get_method_used(word, rules, lookup)

        # Get syllable breakdown
        syllables = parse_syllables(word)

        # Get transcription
        try:
            transcription = transcribe(word, rules)
        except Exception as e:
            transcription = f"ERROR: {str(e)}"

        result_item = {
            "thai": word,
            "meaning_en": item["meaning_en"],
            "phonetic_cs": transcription,
            "method_used": method,
            "syllable_breakdown": syllables
        }
        results.append(result_item)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate phonetic output for the top 200 Thai test words.")
    parser.add_argument("--input", default="data/test200_thai.json", help="Path to input test words (default: data/test200_thai.json)")
    parser.add_argument("--output", default="data/test200_thai_cs.json", help="Path to output transcribed test data (default: data/test200_thai_cs.json)")
    args = parser.parse_args()

    main(args.input, args.output)
