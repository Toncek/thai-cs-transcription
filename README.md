# Thai to Czech & Slovak Phonetics Transcriber (`thai-cs-transcription`)

[![CI](https://github.com/Toncek/thai-cs-transcription/actions/workflows/ci.yml/badge.svg)](https://github.com/Toncek/thai-cs-transcription/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg?logo=python&logoColor=white)](requirements.txt)

![Thai to Czech & Slovak Phonetics Banner](docs/assets/readme_banner.png)

Deterministic, zero-LLM Thai-to-Czech/Slovak phonetic transcription engine, syllable-structure X-ray analyzer, and data-quality pipeline powering [`thai-vocab-pro-smart-srs`](https://github.com/Toncek/thai-vocab-pro-smart-srs).

- **Try the live interactive demo:** [Thai Syllable X-Ray](https://toncek.github.io/anton_skapik_cv/apps/) — inspect live Thai-to-Czech/Slovak phonetics and syllable decomposition in the browser.
- **Hybrid deterministic architecture:** Combines a curated phonological rule engine (`spec/rules.json`, `75.12%` rules-only on 2,231 unique entries in `data/train.json`) with an exact exception cache (`src/lookup.json`, `100.00%` with-lookup coverage) and `pythainlp` word/subword segmentation.
- **End-to-end engineering rigor:** Includes strict dataset auditing (`tools/audit_train.py --strict`), cross-repo phonetic drift detection (`tools/sync_vocab_pro.py`), Anki/Flutter curriculum generation, and automated CI on Python 3.12.

## Source of Truth

- **`data/train.json`**: Canonical dataset of Thai words (`th`), Czech/Slovak meanings (`cz`, `sk`), and curated Czech/Slovak phonetic readings (`czph`, `skph`). `czph` and `skph` in `data/train.json` are the source of truth synced into `thai-vocab-pro-smart-srs`.
- **`spec/rules.json` & `spec/transcription_rules.md`**: Machine- and human-readable phonological rules (initials, finals, vowels, compound vowels, Czech `d/t/n/l + i/í -> y/ý` normalization, `็`, leading `ห`/`อ`, `ฤ`/`ฦ`, `รร`, `์`).
- **`src/lookup.json`**: Exception cache generated from `data/train.json` storing entries where the pure rule engine differs from the curated `czph` (so exact `train.json` readings always win at runtime).
- **`src/transcriber.py`**: Deterministic transcription and syllable X-ray (`explain_word_structure`) engine. Zero LLM calls at runtime.

## Environment Setup

Always run scripts and tests inside the local `.venv` where `pythainlp` is installed. Running bare `pytest` or system `python3` without `pythainlp` causes `subword_tokenize` to fail to import and silently fall back without word boundaries (e.g., `araj` instead of `a raj`).

```bash
make venv
# or manually:
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -c "import pythainlp; print(pythainlp.__version__)"
```

## Makefile Workflows

Run `make help` for the quick list, or use the targets below (defaults: `PY=.venv/bin/python`, `VOCAB_PRO=../thai-vocab-pro-smart-srs`):

- **`make venv`**: Creates `.venv` and installs `requirements.txt` (`pythainlp`, `pytest`).
- **`make test`**: Runs `PYTHONPATH=. .venv/bin/python -m pytest tests/ -q`.
- **`make audit`**: Runs `tools/audit_train.py` and writes `reports/train_audit.md`.
- **`make audit-oov`**: Runs `tools/audit_train.py --oov` (includes `pythainlp` dictionary OOV check).
- **`make fix-thai`**: Runs `tools/audit_train.py --fix` to apply mechanical Thai cleanups in `data/train.json`.
- **`make lookup`**: Runs `build_lookup.py --fresh` to rebuild `src/lookup.json` from scratch.
- **`make eval`**: Runs `tools/eval_rules.py` to compute rules-only and with-lookup accuracy -> `reports/eval.md`.
- **`make word W=ครับ`**: Debugs a single Thai word via `tools/eval_rules.py --word` (prints rule transcription and syllable breakdown).
- **`make sync-dry`**: Dry-run sync of `czph`/`skph` from `data/train.json` against `$(VOCAB_PRO)` -> `reports/vocab_pro_sync.md`.
- **`make sync`**: Writes drifted `czph`/`skph` (and swapped `cz`/`czph` fields) into `$(VOCAB_PRO)/assets/chapters/chapter_*.json`.
- **`make sync-check`**: Exits with code `1` if `$(VOCAB_PRO)` has any phonetic drift vs `data/train.json`.
- **`make app-test`**: Runs Flutter content & syllable-integrity tests in `$(VOCAB_PRO)`.
- **`make all`**: Runs `test`, `audit`, `lookup`, `eval`, and `sync-dry` in sequence.

## Main CLI Usage (`app.py`)

```bash
# Command-line argument
.venv/bin/python app.py "สวัสดี"

# Interactive stdin / piped input
echo "ภาษาไทย" | .venv/bin/python app.py

# Custom rules file or help
.venv/bin/python app.py "สวัสดี" --rules spec/rules.json
.venv/bin/python app.py --help
```

## Complete Script Reference

### 1. Core Engine & CLI

- **`src/transcriber.py`**: Core library implementing `normalize_thai_text()`, `parse_syllables()`, `transcribe()`, and `explain_word_structure()`.
  - Normalizes legacy PUA tone/vowel glyphs (`\uf705`–`\uf71a`) and decomposed sara am (`\u0e4d\u0e32` -> `ำ`).
  - Tokenizes Thai input with `pythainlp.tokenize.subword_tokenize`, merges longest matches from `src/lookup.json` and `spec/rules.json["exceptions"]`, and segments syllables handling consonant clusters, leading `ห`/`อ`, `รร` (ro han), `ฤ`/`ฦ`, compound vowels, `็` (mai taikhu), `์` (karant), `ๆ` (maiyamok), and punctuation spacing.
  - `explain_word_structure()` returns per-syllable dictionaries (`raw_syllable`, `initial_consonant`, `vowel_pattern`, `final_consonant`, `tone_mark`, `transcribed_syllable`) used by `thai-vocab-pro-smart-srs`'s Syllable Lego game.
- **`app.py`**: CLI wrapper around `src/transcriber.py`. Accepts Thai text via positional CLI args or `stdin` and prints Czech/Slovak phonetic transcription.
  - Usage: `.venv/bin/python app.py ["Thai text"] [--rules spec/rules.json]`

### 2. Maintenance, Audit, Evaluation & Cross-Repo Sync (`tools/`, `build_lookup.py`)

- **`tools/_common.py`**: Shared library used by `tools/*.py` and `build_lookup.py`. Provides `load_json()`, `save_json()`, `clean_thai()`, `norm_key()`, `iter_train_words()`, and `build_train_index()` (deduplicates `data/train.json` by normalized Thai key, picking the most frequent `czph` on conflicts and recording all `variants`).
- **`tools/audit_train.py`**: Audits `data/train.json` for empty fields, PUA characters (`U+E000`–`U+F8FF`), decomposed sara am (`\u0e4d`), spaces before combining marks, tone/vowel ordering issues, Thai script leaking into `czph`/`skph`, `czph != skph`, suspected `cz` <-> `czph` swaps (via pure rule similarity), phonetic conflicts across chapters, and optional `pythainlp` dictionary OOV tokens. Writes `reports/train_audit.md`.
  - Usage: `.venv/bin/python tools/audit_train.py [--input data/train.json] [--report reports/train_audit.md] [--oov] [--fix] [--fix-swaps] [--no-swap-check] [--strict]`
  - `--fix` applies mechanical Thai normalization in-place; `--fix-swaps` swaps reversed `cz`/`czph` and `sk`/`skph`; `--strict` exits `1` if any `ERROR` remains.
- **`tools/eval_rules.py`**: Evaluates `src/transcriber.py` against unique entries in `data/train.json` in two modes (`rules-only` with `_LOOKUP_CACHE = {}` and `with-lookup`), categorizes rule failures (`whitespace`, `vowel-length/diacritics`, `other`), and writes `reports/eval.md`. With `--word`, prints pure-rule output and syllable breakdown for one word.
  - Usage: `.venv/bin/python tools/eval_rules.py [--input data/train.json] [--report reports/eval.md] [--top 80] [--word ครับ]`
- **`tools/sync_vocab_pro.py`**: Syncs `czph`/`skph` (and fixes swapped `cz`/`czph`) from `data/train.json` into `../thai-vocab-pro-smart-srs/assets/chapters/chapter_*.json`. Dry-run by default; writes `reports/vocab_pro_sync.md`.
  - Usage: `.venv/bin/python tools/sync_vocab_pro.py [--input data/train.json] [--vocab-pro ../thai-vocab-pro-smart-srs] [--report reports/vocab_pro_sync.md] [--apply] [--meaning-match] [--fix-thai] [--check]`
  - Note: `--meaning-match` falls back to unique `(cz, sk)` pairs when Thai keys differ — inspect the dry-run report carefully before applying, because distinct Thai synonyms with identical Czech/Slovak glosses (e.g., `อ่อน` vs `สว่าง`) will also match by meaning. `--fix-thai` additionally replaces app `th` and regenerates `syllables` for meaning matches. `--check` exits `1` if any drift exists.
- **`build_lookup.py`**: Runs the pure rule engine (`_LOOKUP_CACHE = {}`) over `data/train.json` via `tools._common.build_train_index` and stores every failing `th -> czph` pair into `src/lookup.json` (sorted by key).
  - Usage: `.venv/bin/python build_lookup.py [--input data/train.json] [--output src/lookup.json] [--fresh]`
  - Pass `--fresh` to discard stale entries (e.g., after repairing Thai spellings in `data/train.json`).

### 3. Anki & Flutter Curriculum Generators (`anki/`)

- **`anki/chapters_definitions.py`**: Python module defining `CHAPTERS` (80 chapters with Thai words, Czech/Slovak/English translations, and example sentences).
- **`anki/generate_chapters.py`**: Reads `anki/chapters_definitions.py`, transcribes every word and sentence via `src.transcriber.transcribe()`, generates word `syllables` breakdowns via `explain_word_structure()`, strips `?` while logging warnings to `anki/transcription_warnings.json`, and writes `anki/chapters/chapter_01..80.json`, `anki/chapters.json`, and `anki/chapters_summary.md`.
  - Usage: `.venv/bin/python anki/generate_chapters.py`
- **`anki/generate_script_lessons.py`**: Builds `anki/script_curriculum.json` combining `spec/rules.json` mappings, hardcoded `CONSONANTS_META` / `VOWELS_META` metadata, character frequency counts from `anki/chapters/` (or `data/train.json`), and bullet-point rules parsed from `spec/transcription_rules.md` and `spec/EDGE_CASES.md`.
  - Usage: `.venv/bin/python anki/generate_script_lessons.py`

### 4. Evaluation, Golden Set & Corpus Pipeline

- **`evaluate_train.py`**: Thin CLI wrapper delegating to `tools/eval_rules.run()` over `data/train.json` and printing `Total`, `Correct`, `Accuracy`, and `Rules-only` summary to stdout (for detailed breakdown use `tools/eval_rules.py`).
  - Usage: `.venv/bin/python evaluate_train.py [--input data/train.json]`
- **`build_goldens.py`**: Randomly samples a deterministic held-out evaluation set (`--seed 1337`, `--ratio 0.1`) from `src/lookup.json` into `tests/test_goldens.json`.
  - Usage: `.venv/bin/python build_goldens.py [--input src/lookup.json] [--output tests/test_goldens.json] [--seed 1337] [--ratio 0.1]`
- **`collect_data.py`**: Downloads Thai Wikipedia pages (`ประเทศไทย`, `ภาษาไทย`) and the PyThaiNLP `tnc_freq.txt` wordlist via HTTP (`requests`, `beautifulsoup4`), writing `data/wiki_source_raw.txt`, `data/natural_paragraph.txt`, `data/extended_vocab.json`, and `data/corpus_sources.json` (filtering out words already in `train.json` or `test200_thai.json`).
  - Usage: `.venv/bin/python collect_data.py`
- **`prepare_test.py`**: Tokenizes `data/wiki_source_raw.txt` with `pythainlp.tokenize.word_tokenize(..., engine='newmm')`, saves pure-Thai tokens to `data/wiki_words.json`, excludes words in `data/train.json` / `data/test200_thai.json` to prevent leakage, and merges up to 300 wiki + 300 `extended_vocab.json` words into `data/corpus_test.json`.
  - Usage: `.venv/bin/python prepare_test.py [--input data/wiki_source_raw.txt] [--output data/corpus_test.json]`
- **`transcribe_corpus.py`**: Transcribes `data/corpus_test.json` into `data/corpus_test_results.json` (recording `method_used`, `syllable_count`, `has_unknown_char`, and structural `flags`) and also transcribes `data/natural_paragraph.txt` into `reports/paragraph_transcription.md`.
  - Usage: `.venv/bin/python transcribe_corpus.py [--input data/corpus_test.json] [--output data/corpus_test_results.json]`
- **`analyze_results_objective.py`**: Reads `data/corpus_test_results.json` and `reports/unknown_chars.md`, computes rule/lookup/exception counts and 1–4+ syllable complexity buckets, and writes `reports/corpus_analysis.md`.
  - Usage: `.venv/bin/python analyze_results_objective.py [--input data/corpus_test_results.json]`
- **`generate_dataset.py`**: Parses `tnc_freq_head.txt`, translates up to `--limit` (default 200) Thai words to English via `deep_translator.GoogleTranslator`, and writes `data/test200_thai.json`.
  - Usage: `.venv/bin/python generate_dataset.py [--input tnc_freq_head.txt] [--output data/test200_thai.json] [--limit 200]`
- **`generate_test_data.py`**: Transcribes `data/test200_thai.json` with `src.transcriber`, records `method_used` and `syllable_breakdown`, and writes `data/test200_thai_cs.json`.
  - Usage: `.venv/bin/python generate_test_data.py [--input data/test200_thai.json] [--output data/test200_thai_cs.json]`
- **`generate_report.py`**: Summarizes `data/test200_thai_cs.json` into a Markdown word table (`--output-table`, default `reports/test200_table.md`) and an analytical breakdown (`--output-analysis`, default `reports/test200_analysis.md`).
  - Usage: `.venv/bin/python generate_report.py [--input data/test200_thai_cs.json] [--output-table reports/test200_table.md] [--output-analysis reports/test200_analysis.md]`

Run `.venv/bin/python <script.py> --help` for exact CLI options on parameterized scripts.
