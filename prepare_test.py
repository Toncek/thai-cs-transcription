import json
import re
from pythainlp.tokenize import word_tokenize

def is_valid_thai_word(word):
    # Strip punctuation, numbers, romanized text, non-Thai chars
    # Allowed Thai chars range \u0e00-\u0e7f
    if len(word) < 2:
        return False
    if not all('\u0e00' <= c <= '\u0e7f' for c in word):
        return False
    return True

import argparse

def main(input_raw, output_corpus):
    # 1. Tokenize wiki source
    try:
        with open(input_raw, 'r', encoding='utf-8') as f:
            text = f.read()
    except FileNotFoundError:
        text = ""

    tokens = word_tokenize(text, engine='newmm')
    wiki_words_set = set()
    wiki_words_list = []

    for token in tokens:
        token = token.strip()
        if is_valid_thai_word(token) and token not in wiki_words_set:
            wiki_words_set.add(token)
            wiki_words_list.append({
                "thai": token,
                "source": "wikipedia"
            })

    with open('data/wiki_words.json', 'w', encoding='utf-8') as f:
        json.dump(wiki_words_list, f, ensure_ascii=False, indent=2)

    # 2. Merge with extended vocab
    try:
        with open('data/extended_vocab.json', 'r', encoding='utf-8') as f:
            extended_vocab = json.load(f)
    except FileNotFoundError:
        extended_vocab = []

    # Load train and test sets to avoid leakage
    existing_words = set()

    # Get train words
    try:
        with open('data/train.json', 'r', encoding='utf-8') as f:
            train_data = json.load(f)
            if "chapters" in train_data:
                for chapter in train_data["chapters"]:
                    for word in chapter.get("words", []):
                        if "th" in word:
                            existing_words.add(word["th"])
            elif isinstance(train_data, list):
                for item in train_data:
                    if "thai" in item:
                        existing_words.add(item["thai"])
                    elif "th" in item:
                        existing_words.add(item["th"])
    except FileNotFoundError:
        pass

    # Get test200 words
    try:
        with open('data/test200_thai.json', 'r', encoding='utf-8') as f:
            test_data = json.load(f)
            for item in test_data:
                existing_words.add(item["thai"])
    except FileNotFoundError:
        pass

    corpus_test = []
    corpus_words = set()

    for item in wiki_words_list:
        word = item["thai"]
        if word not in existing_words and word not in corpus_words:
            corpus_words.add(word)
            corpus_test.append(item)
            if len(corpus_test) >= 300: # try to balance sources
                break

    for item in extended_vocab:
        word = item["thai"]
        if word not in existing_words and word not in corpus_words:
            corpus_words.add(word)
            corpus_test.append({
                "thai": word,
                "source": "extended_vocab",
                "meaning_en": item.get("meaning_en", "")
            })
            if len(corpus_test) >= 600:
                break

    with open(output_corpus, 'w', encoding='utf-8') as f:
        json.dump(corpus_test, f, ensure_ascii=False, indent=2)

    print(f"Prepared {output_corpus} with {len(corpus_test)} words.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tokenize and prepare Thai source material for tests.")
    parser.add_argument("--input", default="data/wiki_source_raw.txt", help="Path to raw wiki source text (default: data/wiki_source_raw.txt)")
    parser.add_argument("--output", default="data/corpus_test.json", help="Path to output corpus JSON (default: data/corpus_test.json)")
    args = parser.parse_args()

    main(args.input, args.output)
