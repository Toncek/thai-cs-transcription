import json
import os
import glob
import pytest

CHAPTERS_DIR = "anki/chapters"
MANIFEST_FILE = "anki/chapters.json"

def test_80_chapters_exist():
    files = glob.glob(os.path.join(CHAPTERS_DIR, "chapter_*.json"))
    assert len(files) == 80, f"Expected 80 chapters, found {len(files)}"

def test_chapter_files_valid_and_schema():
    files = glob.glob(os.path.join(CHAPTERS_DIR, "chapter_*.json"))

    for file in files:
        with open(file, 'r', encoding='utf-8') as f:
            chapter = json.load(f)

        # Top-level keys
        for key in ['id', 'blockId', 'name', 'name_en', 'orderIndex', 'words']:
            assert key in chapter, f"Missing {key} in {file}"

        assert isinstance(chapter['words'], list)
        assert len(chapter['words']) > 0, f"Words list empty in {file}"

        seen_word_ids = set()
        for word in chapter['words']:
            for w_key in ['th', 'cz', 'sk', 'en', 'czph', 'skph']:
                assert w_key in word, f"Missing {w_key} in word {word.get('id', 'unknown')} in {file}"
                assert word[w_key] is not None and word[w_key] != "", f"Empty or null {w_key} in word {word.get('id', 'unknown')} in {file}"

            # Note: the prompt says "no duplicate word identifiers exist within any chapter"
            # we need to make sure the words actually have an `id` field.
            assert 'id' in word, f"Word missing 'id' in {file}"
            assert word['id'] not in seen_word_ids, f"Duplicate word id {word['id']} in {file}"
            seen_word_ids.add(word['id'])
        if 'sentences' in chapter:
            for sentence in chapter['sentences']:
                for s_key in ['th', 'cz', 'sk', 'en', 'czph', 'skph']:
                    assert s_key in sentence, f"Missing {s_key} in sentence {sentence.get('id', 'unknown')} in {file}"
                    assert sentence[s_key] is not None and sentence[s_key] != "", f"Empty or null {s_key} in sentence {sentence.get('id', 'unknown')} in {file}"


def test_manifest_file_exists():
    assert os.path.exists(MANIFEST_FILE), f"Manifest file {MANIFEST_FILE} not found"
    with open(MANIFEST_FILE, 'r', encoding='utf-8') as f:
        manifest = json.load(f)
    assert isinstance(manifest, list)
    assert len(manifest) == 80, f"Expected 80 chapters in manifest, found {len(manifest)}"

    for chapter in manifest:
        assert 'name_en' in chapter, f"Missing name_en in manifest chapter {chapter.get('id', 'unknown')}"

