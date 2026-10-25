import json
import os
import pytest

def load_rules():
    with open("spec/rules.json", "r", encoding="utf-8") as f:
        return json.load(f)

def load_curriculum():
    with open("anki/script_curriculum.json", "r", encoding="utf-8") as f:
        return json.load(f)

def test_script_curriculum_structure():
    curriculum = load_curriculum()
    assert "consonants" in curriculum
    assert "vowels" in curriculum
    assert "script_modules" in curriculum

def test_script_curriculum_consonants():
    rules = load_rules()
    curriculum = load_curriculum()

    consonants = {c["char"]: c for c in curriculum["consonants"]}
    for initial in rules["initials"]:
        assert initial in consonants

    for c in curriculum["consonants"]:
        assert "name" in c
        assert "class" in c
        assert "hint" in c
        assert "explanation" in c

def test_script_curriculum_vowels():
    rules = load_rules()
    curriculum = load_curriculum()

    vowels = {v["char"]: v for v in curriculum["vowels"]}
    all_rules_vowels = {**rules["vowels"], **rules["compound_vowels"]}
    for v in all_rules_vowels:
        assert v in vowels

    for v in curriculum["vowels"]:
        assert "pattern" in v
        assert "position" in v
        assert "length" in v
        assert "explanation" in v
        assert "transcription" in v

def test_script_curriculum_modules():
    curriculum = load_curriculum()
    modules = curriculum["script_modules"]

    # Needs to be exactly 80 modules
    assert len(modules) == 80

    for i, m in enumerate(modules):
        assert m["chapter_id"] == i + 1
        assert "consonants" in m
        assert "vowels" in m
        assert "rules" in m

    # Ensure all consonants and vowels are mapped
    all_mapped_cons = []
    all_mapped_vowels = []
    for m in modules:
        all_mapped_cons.extend(m["consonants"])
        all_mapped_vowels.extend(m["vowels"])

    for c in curriculum["consonants"]:
        assert c["char"] in all_mapped_cons

    for v in curriculum["vowels"]:
        assert v["char"] in all_mapped_vowels
