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
Build a rule-based transcription system that converts arbitrary Thai script words into a Czech-oriented phonetic transcription readable by a native Czech or Slovak speaker.

This is NOT English romanization. This is NOT standard RTGS output.
Output must follow Czech reading conventions.

## Environment and Testing
- **Sanity check**: Run `python3 -c "import pythainlp; print(pythainlp.__version__)"` to verify `pythainlp` is active in your current environment before running tests or regenerating chapters.
- **Execution rule**: All tests and scripts MUST be executed via `python3 -m pytest` (or `PYTHONPATH=. python3 -m pytest tests/`) and `python3 <script.py>` (e.g., `python3 anki/generate_chapters.py`) rather than a bare `pytest` command.
- **Reason**: A bare `pytest` may invoke a global interpreter without `pythainlp` installed. If `pythainlp` is missing, `subword_tokenize` fails to import and the transcriber silently falls back to omitting spaces between words, causing unexpected transcription bugs (e.g., producing `araj` instead of `a raj`).

## Input
- Training data: `data/train.json`
- Each item is a JSON object with at minimum:
  - `thai`: Thai script word (string)
  - `phonetic_cs`: desired Czech phonetic transcription (string)

## Output
The agent must create and maintain:
- `spec/transcription_rules.md` — human-readable rule specification
- `spec/rules.json` — machine-readable rules
- `spec/edge_cases.md` — ambiguities, conflicts, unresolved patterns
- `src/transcriber.py` — deterministic rule engine in Python
- `tests/test_transcriber.py` — automated tests
- `tests/test_goldens.json` — held-out gold evaluation set (sampled from training data)
- `reports/eval.md` — accuracy report over the gold set

## Czech phonetic conventions
- Long vowels → double the vowel letter (e.g. `aa`, `ii`, `uu`) or use `á`, `í`, `ú`
- Aspiration → do not use `ph`, `th`, `kh` (English style). Use `p`, `t`, `k` for unaspirated and document aspirated separately
- Final consonants → apply Thai final consonant rules (e.g. final ง → `ng`, final บ/ด/ก are unreleased, map to Czech equivalents)
- Silent letters → mark in edge_cases.md, do not output them
- Tones → not represented in output unless training pairs show a consistent pattern
- Short vowels: a, e, i, o, u
- Long vowels: aa, ee, ii, oo, uu (or with diacritics)

## Mai taikhu (็) handling
The character ็ is a vowel shortening marker. It does NOT shorten the vowel in output but signals:
- Short vowel where the vowel would otherwise be long
- Replace any "?" output for ็ with the short vowel form
- Examples:
  - เล็ก -> lek (not lé?k)
  - เป็น -> pen (not pé?n)
  - เห็น -> hen (not néh?)
- Never emit literal "?" for ็ in final output.

## Method the agent must follow
1. Analyze all pairs in `data/train.json`
2. Infer mappings for:
   - Initial consonants (onset)
   - Vowel patterns (short/long, position, compound vowels)
   - Final consonants
   - Silent characters
   - Special clusters and loanwords
   - Mai taikhu ็ handling (short vowel marker, no question marks in output)
3. Write all rules into `spec/transcription_rules.md`
4. Encode rules into `spec/rules.json`
5. Implement `src/transcriber.py` as a deterministic rule engine
6. Sample 10% of pairs as a held-out gold set → `tests/test_goldens.json`
7. Run transcriber against gold set, compute accuracy
8. Write full eval report to `reports/eval.md`
9. Write all unresolved or conflicting examples to `spec/edge_cases.md`

## Hard constraints
- Do NOT produce English-style romanization
- Do NOT modify or overwrite `data/train.json`
- Do NOT silently normalize inconsistencies — always document them in `spec/edge_cases.md`
- Every rule must be traceable to at least 3 training examples
- Rules with fewer than 3 examples go to `spec/edge_cases.md` as unconfirmed
- If a pattern is ambiguous (same Thai input, different Czech outputs), report it as a conflict
- Keep the transcriber deterministic and testable
- All files must be UTF-8 encoded

## Additional project rules from updated main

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
