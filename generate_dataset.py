import json
import time
from deep_translator import GoogleTranslator

import argparse

def is_thai(word):
    return all('\u0e00' <= c <= '\u0e7f' for c in word)

def main(input_path, output_path, limit):
    # Read the first frequent words
    words = []
    try:
        with open(input_path, "r") as f:
            for line in f:
                parts = line.strip().split("\t")
                if len(parts) >= 1:
                    words.append(parts[0])
    except FileNotFoundError:
        pass

    # Filter out non-Thai or punctuation
    words = [w for w in words if is_thai(w)]

    # Try to get the limited number of words
    words = words[:limit]

    translator = GoogleTranslator(source='th', target='en')
    test_set = []

    for word in words:
        try:
            meaning = translator.translate(word)
            test_set.append({
                "thai": word,
                "meaning_en": meaning,
                "source_url": "https://github.com/PyThaiNLP/pythainlp/blob/dev/pythainlp/corpus/tnc_freq.txt"
            })
            time.sleep(0.1) # Be nice to the API
        except Exception as e:
            print(f"Error translating {word}: {e}")
            continue

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(test_set, f, ensure_ascii=False, indent=2)

    print(f"Generated {len(test_set)} words to {output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generates a test dataset of top Thai words from frequencies.")
    parser.add_argument("--input", default="tnc_freq_head.txt", help="Path to input frequencies text file (default: tnc_freq_head.txt)")
    parser.add_argument("--output", default="data/test200_thai.json", help="Path to output dataset (default: data/test200_thai.json)")
    parser.add_argument("--limit", type=int, default=200, help="Maximum number of words to translate and output (default: 200)")
    args = parser.parse_args()

    main(args.input, args.output, args.limit)
