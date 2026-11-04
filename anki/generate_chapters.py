import sys
import os
import json
import datetime

# Add parent directory to path so we can import src.transcriber
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.transcriber import transcribe, explain_word_structure, load_rules
from anki.chapters_definitions import CHAPTERS

def main():
    rules = load_rules()
    warnings = []
    summary = []

    os.makedirs("anki/chapters", exist_ok=True)
    manifest = []

    for idx, chapter in enumerate(CHAPTERS):
        chapter_id_int = chapter['chapter_id']
        chapter_id_str = f"{chapter_id_int:02d}"

        # Flutter app required schema mapping
        flutter_chapter = {
            "id": chapter_id_int,
            "blockId": 1 + ((chapter_id_int - 1) // 10), # Assuming blocks of 10 chapters
            "name": chapter.get("title_cz", f"Chapter {chapter_id_int}"),
            "name_en": chapter.get("title_en", f"Chapter {chapter_id_int}"),
            "orderIndex": chapter_id_int - 1,
            "words": [],
            "sentences": []
        }

        # Process words
        for w_idx, word in enumerate(chapter["words"]):
            czph = transcribe(word["th"], rules)
            if "?" in czph:
                warnings.append({"type": "word", "th": word["th"], "czph": czph, "chapter": chapter_id_str})
                # Fallback: remove the '?' so the raw output does not contain it
                czph = czph.replace("?", "")

            syllables_breakdown = explain_word_structure(word["th"], rules)
            flutter_word = {
                "id": f"w_{chapter_id_int}_{w_idx}",
                "th": word["th"],
                "cz": word["cz"],
                "sk": word["sk"],
                "en": word["en"],
                "czph": czph,
                "skph": czph, # Set skph equal to czph
                "syllables": syllables_breakdown
            }
            flutter_chapter["words"].append(flutter_word)

        # Process sentences
        for s_idx, sentence in enumerate(chapter.get("sentences", [])):
            czph = transcribe(sentence["th"], rules)
            if "?" in czph:
                warnings.append({"type": "sentence", "th": sentence["th"], "czph": czph, "chapter": chapter_id_str})
                czph = czph.replace("?", "")

            flutter_sentence = {
                "id": f"s_{chapter_id_int}_{s_idx}",
                "th": sentence["th"],
                "cz": sentence["cz"],
                "sk": sentence["sk"],
                "en": sentence["en"],
                "czph": czph,
                "skph": czph
            }
            flutter_chapter["sentences"].append(flutter_sentence)

        # Save chapter
        filename = f"anki/chapters/chapter_{chapter_id_str}.json"
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(flutter_chapter, f, ensure_ascii=False, indent=2)

        # Add to manifest
        manifest.append({
            "id": flutter_chapter["id"],
            "blockId": flutter_chapter["blockId"],
            "name": flutter_chapter["name"],
            "name_en": flutter_chapter["name_en"],
            "orderIndex": flutter_chapter["orderIndex"],
            "wordsCount": len(flutter_chapter["words"]),
            "sentencesCount": len(flutter_chapter["sentences"])
        })

        summary.append({
            "chapter": chapter_id_str,
            "title": flutter_chapter["name"],
            "words": len(flutter_chapter["words"]),
            "sentences": len(flutter_chapter["sentences"]),
            "warnings": sum(1 for w in warnings if w["chapter"] == chapter_id_str)
        })

    # Save manifest
    with open("anki/chapters.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # Save warnings
    with open("anki/transcription_warnings.json", "w", encoding="utf-8") as f:
        json.dump(warnings, f, ensure_ascii=False, indent=2)

    # Save summary markdown
    with open("anki/chapters_summary.md", "w", encoding="utf-8") as f:
        f.write(f"Regenerated on: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total Warnings: {len(warnings)}\n\n")
        f.write("# Chapters Summary\n\n")
        f.write("| Chapter | Title | Words | Sentences | Warnings |\n")
        f.write("|---------|-------|-------|-----------|----------|\n")
        for s in summary:
            f.write(f"| {s['chapter']} | {s['title']} | {s['words']} | {s['sentences']} | {s['warnings']} |\n")

if __name__ == "__main__":
    main()
