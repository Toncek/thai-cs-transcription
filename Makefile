PY ?= .venv/bin/python
VOCAB_PRO ?= ../thai-vocab-pro-smart-srs

.PHONY: help venv audit audit-oov fix-thai lookup eval word test sync-dry sync sync-check app-test all

help:
	@echo "Targets:"
	@echo "  venv        Create .venv and install requirements.txt"
	@echo "  test        Run pytest suite"
	@echo "  audit       Audit data/train.json -> reports/train_audit.md"
	@echo "  audit-oov   Audit data/train.json with pythainlp OOV checks"
	@echo "  fix-thai    Clean Thai text in data/train.json"
	@echo "  lookup      Rebuild src/lookup.json from scratch (--fresh)"
	@echo "  eval        Evaluate rules-only and with-lookup accuracy -> reports/eval.md"
	@echo "  word        Debug single word (make word W=ครับ)"
	@echo "  sync-dry    Dry-run sync against VOCAB_PRO"
	@echo "  sync        Apply sync to VOCAB_PRO chapter files"
	@echo "  sync-check  Exit 1 if VOCAB_PRO has transcription drift"
	@echo "  app-test    Run Flutter content tests in VOCAB_PRO"
	@echo "  all         Run test, audit, lookup, eval, sync-dry"

venv:
	python3 -m venv .venv
	$(PY) -m pip install -r requirements.txt

audit:
	$(PY) tools/audit_train.py

audit-oov:
	$(PY) tools/audit_train.py --oov

fix-thai:
	$(PY) tools/audit_train.py --fix

lookup:
	$(PY) build_lookup.py --fresh

eval:
	$(PY) tools/eval_rules.py

word:
	$(PY) tools/eval_rules.py --word "$(W)"

test:
	PYTHONPATH=. $(PY) -m pytest tests/ -q

sync-dry:
	$(PY) tools/sync_vocab_pro.py --vocab-pro $(VOCAB_PRO) --meaning-match

sync:
	$(PY) tools/sync_vocab_pro.py --vocab-pro $(VOCAB_PRO) --meaning-match --apply

sync-check:
	$(PY) tools/sync_vocab_pro.py --vocab-pro $(VOCAB_PRO) --meaning-match --check

app-test:
	cd $(VOCAB_PRO) && flutter test test/curriculum_content_validator_test.dart test/data/chapters_syllable_integrity_test.dart

all: test audit lookup eval sync-dry
