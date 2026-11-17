# Improvement Backlog (`thai-cs-transcription`)

Completed improvements based on the current audit (`make audit`, `make eval`, `make sync-check`) against `data/train.json` (2,231 unique Thai entries across 2,401 words) and `../thai-vocab-pro-smart-srs` (1,552 chapter words).

---

## 1. Immediate High-ROI Fixes (Data & Lookup Integrity)

- [x] **Close the remaining 8 `with-lookup` failures (`99.63%` -> `100.00%`)**
  - **Done:** Added a second pass in `build_lookup.py` that runs `transcribe()` with `lookup.json` loaded and stores any remaining `th -> czph` mismatches; `with-lookup` now scores `100.00%` (`2231/2231`).

- [x] **Resolve the 28 `CONFLICT` warnings in `data/train.json`**
  - **Done:** Standardized canonical `czph`/`skph` per Thai key in `data/train.json`, moved pronunciation hints out of `czph`, and fixed typos (`ถุงช้อปปิ้ง`). `tools/audit_train.py --strict` reports `ERROR=0 WARN=0` (`0` conflicts).

- [x] **Add the 77 unmatched `thai-vocab-pro-smart-srs` words to `data/train.json`**
  - **Done:** Curated and added the missing entries to `data/train.json` so `tools/sync_vocab_pro.py --meaning-match --all-content --check` reaches `1552/1552` exact matches (`unmatched=0`, `100%`).

---

## 2. Rule Engine Accuracy (`37.26%` rules-only -> `75.12%`)

Current `reports/eval.md` (`rules-only`: `1676/2231`, `75.12%`) remaining breakdown across 555 pure-rule misses: `other: 288`, `vowel-length/diacritics: 141`, `whitespace: 126`.

- [x] **Align `spec/rules.json` and `spec/transcription_rules.md` with actual `train.json` conventions**
  - **Done:** Standardized initial `ง -> ng`, compound `เ-า -> au`, `เ-ีย` after `d/t/n/l` (`líja`/`tyja`/`khýjan`/`klijat`), vowel `ื`/`ือ -> ú`/`u`, and updated `spec/transcription_rules.md` (`ท -> th`, `ๆ` word repetition) along with `tests/test_regressions.py` and `anki/script_curriculum.json`.

- [x] **Fix high-impact Thai syntactic & phonological bugs in `src/transcriber.py`**
  - **Done:** Switched word segmentation to `word_tokenize(..., engine="newmm")`, guarded `หว`/`ผล` in `_can_form_initial_cluster`, expanded `รร` (ro han) in `transcribe()` while keeping `รร` intact for `explain_word_structure()`, handled multi-consonant karant tails and linking vowels, and matched `FALSE_S_TR_STEMS` (`ทร -> s`) across sub-tokens/syllables.

---

## 3. Syllable Breakdown & `thai-vocab-pro-smart-srs` Integration

- [x] **Handle all karant-cluster syllables natively in `parse_syllables()`**
  - **Done:** Supported `Cfinal + Csilent + ์` splitting directly inside `parse_syllables()` and added `tests/test_syllable_assembly.py` mirroring `SyllableLegoGame.assembleSyllableFromSlots()` across `data/train.json` and `../thai-vocab-pro-smart-srs/assets/chapters/chapter_*.json`.

- [x] **Sync sentences, stories, and dialogues (not only chapter `words`)**
  - **Done:** Extended `tools/sync_vocab_pro.py` with `--sentences`, `--stories`, `--dialogues`, and `--all-content`; all `450` chapter sentences, `4` stories (`story_curriculum.json`), and `120` dialogues (`curated_situational_dialogues.dart`) are synced with `0` drift.

- [x] **True Czech vs Slovak phonetic differentiation (`czph` vs `skph`)**
  - **Done:** Added `lang="cz"` vs `lang="sk"` differentiation in `spec/rules.json` and `src/transcriber.py` (Slovak `li`/`lí` -> `ly`/`lý`, leaving Czech `li`/`lí`), covering `42` `CZPH_NE_SKPH` entries in `data/train.json` and synced to `thai-vocab-pro-smart-srs`.

---

## 4. Testing, Tooling & Repo Hygiene

- [x] **Regenerate `tests/test_goldens.json` from repaired `data/train.json` & add CI**
  - **Done:** Regenerated `tests/test_goldens.json` on the cleaned `train.json`/`lookup.json`, added explicit minimum accuracy assertions in `tests/test_transcriber.py`, and added the `.github/workflows/` CI workflow running tests, `tools/audit_train.py --strict`, and `make eval`.

- [x] **Clean up deprecated/redundant scripts**
  - **Done:** Retired `append.py` and `append_top20.py` and consolidated `evaluate_train.py` with `tools/eval_rules.py`.
