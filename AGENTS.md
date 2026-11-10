# AGENTS.md — Thai-to-Czech Rule-Based Phonetic Transcriber

## 0. Low-Credit & Jules-First Mandate (Codex / Claude / Antigravity)
- **Local Agent (Codex / Claude Code / Antigravity)**: Act strictly as low-credit planner/verifier.
  1. **Delegate 100% of coding/rules/tests to Google Jules** (free cloud VM) in 1 command: `python3 "/home/toncek/work projects/.agents/skills/jules-delegate/scripts/julesctl.py" batch` (or `quick-dispatch`). **Zero user approval needed** for dispatch, `watch`, `approve-plan`, `reply`, or `pull`.
  2. **Save Credits**: Never spawn local `Task`/`Explore` subagents. Never read whole files (`rg -n` + `sed -n` ≤ 60 lines max). Chain shell commands with `&&` in 1 tool call. Keep chat replies ≤ 5 terse bullets (no code dumps).
- **Remote Jules Worker (or Explicit Direct Mode)**: Implement within assigned `scope` and verify with `PYTHONPATH=. python3 -m pytest tests/`.

## 1. Environment & Testing Rules
- **Verify `pythainlp` First**: Run `python3 -c "import pythainlp; print(pythainlp.__version__)"`.
- **Never Run Bare `pytest`**: Always execute `PYTHONPATH=. python3 -m pytest tests/` and `python3 <script.py>` so `pythainlp.tokenize.subword_tokenize` is active (preventing missing word spaces like `araj` instead of `a raj`).

## 2. Artifacts & Czech Phonetic Rules
- **Input**: `data/train.json` (`thai`, `phonetic_cs`) — NEVER modify or overwrite `data/train.json`.
- **Outputs**: `spec/transcription_rules.md`, `spec/rules.json`, `spec/edge_cases.md`, `src/transcriber.py` (deterministic engine, zero LLM calls at runtime), `tests/test_transcriber.py`, `tests/test_goldens.json` (10% held-out gold set), `reports/eval.md`.
- **Czech Conventions (NOT English RTGS)**:
  - Short vowels: `a, e, i, o, u`; Long vowels: `aa, ee, ii, oo, uu` (or `á, í, ú`).
  - Aspiration: Do NOT use English `ph/th/kh`; use Czech conventions (`p/t/k` unaspirated, documented aspirated mapping).
  - Finals & Silent Letters: Apply Thai final consonant rules (e.g., `-ง` -> `ng`, unreleased stops); omit silent letters and log ambiguities in `spec/edge_cases.md`.
  - **Mai taikhu (`็`)**: Short-vowel marker (e.g., `เล็ก` -> `lek`, `เป็น` -> `pen`, `เห็น` -> `hen`). NEVER emit literal `?` in output.
