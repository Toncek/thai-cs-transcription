# Thai to Czech Phonetics Transcriber

This is a rule-based transcription system that converts arbitrary Thai script words into a Czech-oriented phonetic transcription readable by a native Czech or Slovak speaker.

## Prerequisites

Before running the application, make sure you have the required dependencies installed:

```bash
pip install -r requirements.txt
```

**Environment Notes:**
It is extremely important to run tests and scripts using the correct Python environment where `pythainlp` is installed. Running a bare `pytest` command may invoke a global interpreter that lacks `pythainlp`, causing the transcriber to silently fall back to character-level processing without spaces (e.g., producing `araj` instead of `a raj`).

Always use `python3 -m pytest` or `PYTHONPATH=. python3 -m pytest tests/` for running tests, and `python3 <script_name>` for scripts.

## Main Usage

You can use the application via `app.py`. It accepts Thai text either as command-line arguments or via standard input (`stdin`).

### Examples

**Command-line argument:**

```bash
python3 app.py "สวัสดี"
```
Output:
```
savatdý
```

**Standard input (interactive mode):**

```bash
python3 app.py
สวัสดี
```
*(Press Enter and it will print the output. Press `Ctrl+C` to exit.)*

**Piping from other commands:**

```bash
echo "ภาษาไทย" | python3 app.py
```

### Help

To see all available options, run:

```bash
python3 app.py --help
```

## Scripts

All the scripts have been updated to support standard `--help` arguments and parameterized inputs.

- **`app.py`**: The main transcription script. Transcribes Thai text to Czech phonetics.
  - Usage: `python3 app.py "Thai text" [--rules spec/rules.json]`
- **`build_lookup.py`**: Builds an exception dictionary (`lookup.json`) from training data.
  - Usage: `python3 build_lookup.py [--input data/train.json] [--output src/lookup.json]`
- **`evaluate_train.py`**: Evaluates transcription accuracy against training data.
  - Usage: `python3 evaluate_train.py [--input data/train.json]`
- **`build_goldens.py`**: Samples goldens from the lookup cache for testing.
  - Usage: `python3 build_goldens.py [--input src/lookup.json] [--output tests/test_goldens.json] [--ratio 0.1]`
- **`analyze_results_objective.py`**: Analyzes corpus test results to find unknown characters and errors.
  - Usage: `python3 analyze_results_objective.py [--input data/corpus_test_results.json]`
- **`transcribe_corpus.py`**: Transcribes the generated test corpus and natural text paragraphs.
  - Usage: `python3 transcribe_corpus.py [--input data/corpus_test.json] [--output data/corpus_test_results.json]`
- **`prepare_test.py`**: Tokenizes and prepares Thai source material for tests.
  - Usage: `python3 prepare_test.py [--input data/wiki_source_raw.txt] [--output data/corpus_test.json]`
- **`generate_test_data.py`**: Generates phonetic output for the top 200 Thai test words.
  - Usage: `python3 generate_test_data.py [--input data/test200_thai.json] [--output data/test200_thai_cs.json]`
- **`generate_report.py`**: Generates Markdown analytical reports from the test outputs.
  - Usage: `python3 generate_report.py [--input data/test200_thai_cs.json] [--output reports/test200_table.md]`
- **`generate_dataset.py`**: Generates a test dataset of top Thai words from frequencies.
  - Usage: `python3 generate_dataset.py [--input tnc_freq_head.txt] [--output data/test200_thai.json]`
- **`collect_data.py`**: Scrapes and collects wiki data for training and testing sources.
  - Usage: `python3 collect_data.py`

Run `python3 <script_name.py> -h` or `--help` for more information on the exact arguments and defaults for each script.
