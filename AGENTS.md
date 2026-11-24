# AGENTS.md

## Shared operating rules: Antigravity + Codex

`AGENTS.md` is the shared source of truth. Use Antigravity (`agy`) with the signed-in Google AI Pro account and Codex (`codex`) with the signed-in ChatGPT Plus account. Actively use both subscriptions for suitable work; neither is a permanent emergency-only fallback. Use official subscription authentication, never API keys, gateways, unofficial OAuth bridges, or paid API billing for normal work.

### Task ownership and provider allocation
- Select one owner per task. Antigravity/Gemini is preferred for broad analysis, specifications, architecture, feature decomposition, cross-cutting design, and complex reasoning. For Unity, prefer it for gameplay/system design, Burst/Jobs architecture, visual direction, and large feature planning.
- Codex is preferred for focused implementation, C#/Kotlin edits, refactoring, Editor/build tooling, tests, compile/debug loops, review, and verification. Codex can own complete features when appropriate. These are defaults, not strict restrictions or quality rankings.
- Use the other agent for independent review only when the task warrants spending the second plan's allowance. Do not start extra agents by default.

### Model preferences and quota
- User preferences, only when available in the current account selector: Antigravity Gemini 4 Argon (High) for complex work; Gemini 3.8 Flash for routine tasks. Codex GPT-6.1 Sol at medium/high reasoning for serious implementation/review; GPT-6 Luna for routine high-volume work; GPT-6 Astra sparingly for unusually hard work only if visible and available in Plus.
- Model names and access change. Check the live selector and account availability; never hard-code model IDs into scripts or assume access.
- Before long Antigravity jobs, check `/usage` (or `/quota` if supported) for both the five-hour refresh window and separate weekly limit. Keep AI Credit Overages at **Never**, and CLI `useG1Credits` false, unless the user explicitly authorizes spending.
- For Codex, check `/status` and the ChatGPT Codex usage dashboard for the model-dependent allowance and reset times; weekly limits may apply. Do not assume the same five-hour schedule as Antigravity.
- When a plan is low, give the next suitable new task to the other agent. Do not treat provider quota percentages as equivalent. Never restart a task on the other provider while the first may have modified files.

### Handoffs, safety, and verification
- Check `git status` before work and preserve unrelated user changes. Before switching agents, update `TASK_HANDOFF.md` or a structured task note with objective, source documents, decisions, modified files, current diff/state, tests/results, and remaining work.
- Never let two agents modify the same working tree concurrently. Independent parallel work requires separate Git worktrees and deliberate review/merge.
- Keep normal sandbox and approval protections. Do not default to unrestricted/yolo/bypass permissions. Always commit (staging only task-related files while preserving unrelated user changes) and push to the active remote branch when you finish work, after required verification passes (unless the user explicitly asks to keep changes uncommitted or a repository has no configured remote).
- Preserve project architecture, domain constraints, documentation hierarchy, build/test commands, and deprecated-design warnings. Run appropriate project checks and report exactly what ran and what did not. Do not run app builds for documentation-only changes without a project-specific reason.
- Read targeted sections and use `rg` for discovery. Keep responses concise; do not dump code or diffs unless requested.

## Project goal
Build a deterministic rule-based transcription and syllable-analysis system that converts arbitrary Thai script words into a Czech/Slovak-oriented phonetic transcription readable by native Czech and Slovak speakers.

This is NOT English romanization. This is NOT standard RTGS output.
Output must follow Czech/Slovak reading conventions.

## Source of Truth & Cross-Repo Sync
- **`data/train.json`** (`chapters[].words[]` with `th`, `cz`, `sk`, `czph`, `skph`) is the **single source of truth** for curated `czph` and `skph` phonetic readings synced into `../thai-vocab-pro-smart-srs`.
- **`spec/rules.json`** and **`src/transcriber.py`** are the source of truth for deterministic rule-based transcription and syllable X-ray (`explain_word_structure`) for unseen words, sentences, and `syllables` breakdowns.
- **`src/lookup.json`** is a generated exception cache (via `build_lookup.py --fresh`) mapping `th -> czph` for `train.json` entries where the pure rule engine diverges from the curated `train.json` reading.
- **Cross-repo sync**: Always run `make sync-dry` before `make sync` to review drift against `../thai-vocab-pro-smart-srs/assets/chapters/chapter_*.json`. Note that `sync_vocab_pro.py --meaning-match` matches unique `(cz, sk)` pairs as a fallback and can match valid Thai synonyms with the same Czech/Slovak translation; prefer exact Thai matches (`tools/sync_vocab_pro.py` without `--meaning-match`) unless repairing known corrupted Thai entries with review.

## Environment and Testing
- **Sanity check**: Run `.venv/bin/python -c "import pythainlp; print(pythainlp.__version__)"` (or `make venv` first if `.venv` is missing) to verify `pythainlp` is active before running tests or scripts.
- **Execution rule**: All tests and scripts MUST be executed via `.venv/bin/python` / `make` (e.g., `make test`, `PYTHONPATH=. .venv/bin/python -m pytest tests/`, `.venv/bin/python anki/generate_chapters.py`) rather than a bare `pytest` or system `python3` command without `pythainlp`.
- **Reason**: A bare `pytest` may invoke a global interpreter without `pythainlp` installed. If `pythainlp` is missing, `subword_tokenize` fails to import and the transcriber silently falls back to omitting spaces between words (e.g., producing `araj` instead of `a raj`).

## Repository Scripts & What Each Script Does

### Makefile (`Makefile`)
Convenience entrypoint using `PY ?= .venv/bin/python` and `VOCAB_PRO ?= ../thai-vocab-pro-smart-srs`:
- `make venv` — create `.venv` and install `requirements.txt`
- `make test` — run `PYTHONPATH=. .venv/bin/python -m pytest tests/ -q`
- `make audit` / `make audit-oov` — audit `data/train.json` (`--oov` adds `pythainlp` dictionary check) -> `reports/train_audit.md`
- `make fix-thai` — run `tools/audit_train.py --fix` (mechanical PUA, sara am, and stray-space repairs in `data/train.json`)
- `make lookup` — rebuild `src/lookup.json` from scratch (`build_lookup.py --fresh`)
- `make eval` — run `tools/eval_rules.py` (rules-only + with-lookup accuracy) -> `reports/eval.md`
- `make word W=ครับ` — debug one Thai word's rule transcription and syllable breakdown
- `make sync-dry` / `make sync` / `make sync-check` — check or apply `czph`/`skph` sync from `data/train.json` into `$(VOCAB_PRO)` -> `reports/vocab_pro_sync.md`
- `make app-test` — run Flutter curriculum & syllable-integrity tests in `$(VOCAB_PRO)`
- `make all` — run `test`, `audit`, `lookup`, `eval`, `sync-dry`

### Maintenance & Pipeline Scripts (`tools/`, `build_lookup.py`)
- **`tools/_common.py`**: Shared JSON/Thai normalization helpers (`load_json`, `save_json`, `clean_thai`, `norm_key`, `iter_train_words`, `build_train_index`). `build_train_index()` deduplicates `data/train.json` by normalized Thai key, resolving conflicts by most frequent `czph` while recording all `variants`.
- **`tools/audit_train.py`**: Audits `data/train.json` for empty fields, PUA glyphs, decomposed `\u0e4d`, spaces before combining marks, vowel/tone order issues, Thai characters in `czph`/`skph`, `czph != skph`, suspected `cz`/`czph` swaps, duplicate conflicts, and optional `--oov` dictionary checks. `--fix` repairs mechanical Thai encoding issues; `--fix-swaps` swaps reversed `cz`/`czph` & `sk`/`skph`; `--strict` exits `1` on any `ERROR`. Writes `reports/train_audit.md`.
- **`tools/eval_rules.py`**: Evaluates `src/transcriber.py` against `data/train.json` in both `rules-only` (`_LOOKUP_CACHE = {}`) and `with-lookup` modes, classifies failures (`whitespace`, `vowel-length/diacritics`, `other`), and writes `reports/eval.md`. With `--word`, prints single-word rules output and `explain_word_structure()` breakdown.
- **`tools/sync_vocab_pro.py`**: Syncs `czph`/`skph` (and fixes reversed `cz`/`czph` swaps) from `data/train.json` into `$(VOCAB_PRO)/assets/chapters/chapter_*.json`, writing `reports/vocab_pro_sync.md`. Dry-run by default; `--apply` writes files; `--meaning-match` enables unique `(cz, sk)` fallback; `--fix-thai` replaces app `th` and regenerates `syllables` for meaning matches; `--check` exits `1` on drift.
- **`build_lookup.py`**: Evaluates pure rules (`_LOOKUP_CACHE = {}`) across `tools._common.build_train_index(train.json)` and writes failing `th -> czph` pairs to `src/lookup.json` (sorted). Use `--fresh` to drop obsolete keys after `data/train.json` repairs.

### Core Engine & CLI (`src/`, `app.py`)
- **`src/transcriber.py`**: Deterministic transcription & syllable parser (`normalize_thai_text`, `parse_syllables`, `transcribe`, `explain_word_structure`). Handles PUA/sara-am normalization, `subword_tokenize` + greedy longest-match lookup, consonant clusters, leading `ห`/`อ`, `รร`, `ฤ`/`ฦ`, compound vowels, `็`, `์`, `ๆ`, and `d/t/n/l + i/í -> y/ý`.
- **`app.py`**: CLI entrypoint reading Thai text from arguments or `stdin` and printing `transcribe()` output (`--rules spec/rules.json`).

### Anki / Curriculum Generators (`anki/`)
- **`anki/chapters_definitions.py`**: Static Python definition (`CHAPTERS`) of 80 curriculum chapters (words, Czech/Slovak/English glosses, sentences).
- **`anki/generate_chapters.py`**: Compiles `anki/chapters_definitions.py` using `transcribe()` and `explain_word_structure()` into `anki/chapters/chapter_01..80.json`, `anki/chapters.json`, `anki/transcription_warnings.json`, and `anki/chapters_summary.md`.
- **`anki/generate_script_lessons.py`**: Generates `anki/script_curriculum.json` from `spec/rules.json`, hardcoded `CONSONANTS_META` / `VOWELS_META`, chapter character frequencies, and rule bullets extracted from `spec/transcription_rules.md` and `spec/EDGE_CASES.md`. Note: `thai-vocab-pro-smart-srs/assets/script_curriculum.json` extends this schema with OBEC stages — do not overwrite it blindly.

### Evaluation, Golden Set & Corpus Scripts (Root)
- **`evaluate_train.py`**: Thin CLI wrapper delegating to `tools/eval_rules.run()` over `data/train.json` (`rules-only` and `with-lookup` accuracy printed to stdout).
- **`build_goldens.py`**: Samples a seeded 10% (`--ratio 0.1`, `--seed 1337`) gold set from `src/lookup.json` into `tests/test_goldens.json`.
- **`collect_data.py`**: Scrapes Thai Wikipedia (`ประเทศไทย`, `ภาษาไทย`) and PyThaiNLP `tnc_freq.txt` into `data/wiki_source_raw.txt`, `data/natural_paragraph.txt`, `data/extended_vocab.json`, and `data/corpus_sources.json`.
- **`prepare_test.py`**: Tokenizes `data/wiki_source_raw.txt` (`word_tokenize(..., engine='newmm')`), writes `data/wiki_words.json`, filters out `train.json` & `test200_thai.json` words, and merges with `data/extended_vocab.json` into `data/corpus_test.json`.
- **`transcribe_corpus.py`**: Runs `transcribe()` on `data/corpus_test.json` -> `data/corpus_test_results.json` and on `data/natural_paragraph.txt` -> `reports/paragraph_transcription.md`.
- **`analyze_results_objective.py`**: Summarizes `data/corpus_test_results.json` and `reports/unknown_chars.md` into `reports/corpus_analysis.md`.
- **`generate_dataset.py`**: Translates up to `--limit` (200) Thai words from `tnc_freq_head.txt` via GoogleTranslator into `data/test200_thai.json`.
- **`generate_test_data.py`**: Runs `transcribe()` and `parse_syllables()` on `data/test200_thai.json` -> `data/test200_thai_cs.json`.
- **`generate_report.py`**: Converts `data/test200_thai_cs.json` into `reports/test200_table.md` and `reports/test200_analysis.md`.

## Input
- Training data & source of truth: `data/train.json`
- Structure: `{"chapters": [{"title": str, "words": [{"cz", "sk", "th", "czph", "skph"}]}]}`

## Output
Maintain:
- `spec/transcription_rules.md` — human-readable rule specification
- `spec/rules.json` — machine-readable rules
- `spec/EDGE_CASES.md` — ambiguities, conflicts, unresolved patterns
- `src/transcriber.py` — deterministic rule engine in Python (zero LLM calls at runtime)
- `src/lookup.json` — generated exception cache from `data/train.json`
- `tests/test_transcriber.py` & `tests/test_regressions.py` — automated tests
- `tests/test_goldens.json` — held-out gold evaluation set
- `reports/eval.md`, `reports/train_audit.md`, `reports/vocab_pro_sync.md` — automated reports

## Czech phonetic conventions
- Long vowels → double the vowel letter (e.g. `aa`, `ii`, `uu`) or use `á`, `í`, `ú`
- Aspiration → do not use `ph`, `th`, `kh` arbitrarily as English style; follow `spec/rules.json` (`k/kh`, `p/ph`, `t/th` per Thai consonant class/phonetics)
- Final consonants → apply Thai final consonant rules (e.g. final ง → `ng`, final บ/ด/ก are unreleased -> `p/t/k`)
- Silent letters → omit from output (e.g. `์` karant, silent leading `ห` before sonorants)
- Tones → not represented in output unless training pairs show a consistent pattern
- Short vowels: a, e, i, o, u; Long vowels: á, é, í, ó, ú, ý (or doubled)

## Mai taikhu (็) handling
The character `็` is a vowel shortening marker:
- Converts long vowels in the syllable to short form (`á->a`, `é->e`, `í->i`, `ó->o`, `ú->u`, `ý->y`)
- Examples: `เล็ก -> lek`, `เป็น -> pen`, `เห็น -> hen`
- Never emit literal `?` for `็` in final output.

## Hard constraints
- Do NOT produce English-style RTGS romanization.
- Do NOT blindly overwrite `data/train.json` without auditing (`make audit`) and preserving curated `czph`/`skph`.
- Do NOT silently hide inconsistencies — document conflicts in `reports/train_audit.md` / `spec/EDGE_CASES.md`.
- Keep the transcriber deterministic, UTF-8 encoded, and testable.

## Local Image Generation (`vega64_generate_image` / `vega64-img`)
- Generate documentation/README visual diagrams and brand assets locally via the `vega64_generate_image` MCP tool or `~/.local/bin/vega64-img` (SDXL Lightning 4-step with `--vae-tiling`; auto-pauses/restarts `vega64-llm.service`).
- **Scope constraint**: Image generation is strictly for documentation and brand visuals; never replace or augment the deterministic rule-based Thai phonetic engine (`src/transcriber.py`, `spec/rules.json`) with LLM or diffusion heuristics.
