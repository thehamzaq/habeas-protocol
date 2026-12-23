.PHONY: help typecheck interpret conformance test drift schemas trace-outputs guard-tests property-tests differential-tests api-tests trace-tests corpus-checks api api-docker clean robustness zenodo-tarball

help:
	@echo "Habeas Protocol: make targets"
	@echo ""
	@echo "  make test                Every check below except drift"
	@echo "  make typecheck           Catala typecheck of every rule module and trace"
	@echo "  make conformance         Hand-written cases per module, plus its #[test] scopes"
	@echo "  make differential-tests  Same random inputs through Catala and Python, compared"
	@echo "  make property-tests      Random invariants on the Catala modules"
	@echo "  make guard-tests         Hostile-input and boundary tests on the Python evaluators"
	@echo "  make trace-tests         Run all 7 trace evaluators"
	@echo "  make api-tests           HTTP API checks that need no database"
	@echo "  make corpus-checks       Validate judgments.json, grading provenance, trace flags"
	@echo ""
	@echo "  make interpret           Run every #[test] scope in rules/ and spike/"
	@echo "  make drift               Compare rule sources with their pinned hashes (network)"
	@echo "  make schemas             Regenerate rules/*__*.schema.json from .catala_en"
	@echo "  make trace-outputs       Regenerate spike/trace-*/output.json and discrepancy.json"
	@echo "  make robustness          Regenerate the static analyses in data/robustness/"
	@echo "  make api                 Start the local HTTP API at :5544"
	@echo "  make api-docker          Build the image and run the API in Docker (loopback only)"
	@echo "  make zenodo-tarball      Build the archive described in ZENODO.md"
	@echo "  make clean               Clear build output and Python caches"
	@echo ""
	@echo "Toolchain (install once): Python 3.11+, and Catala 1.1.0 via"
	@echo "  opam install catala.1.1.0"
	@echo "Everything above is stdlib-only Python."

CATALA = opam exec -- catala

# Both loops exit non-zero if any file fails. Piping catala into grep used
# to hide its exit code, so a type error still counted as a pass.
typecheck:
	@fail=0; for f in rules/*.catala_en spike/trace-*/rule.catala_en; do \
	  printf "%-60s " "$$f"; \
	  if out=$$($(CATALA) typecheck --no-stdlib "$$f" 2>&1); then echo OK; \
	  else echo FAIL; echo "$$out" | tail -15; fail=1; fi; \
	done; exit $$fail

interpret:
	@fail=0; for f in rules/*.catala_en spike/trace-*/rule.catala_en; do \
	  printf "%-60s " "$$f"; \
	  if out=$$($(CATALA) interpret --no-stdlib "$$f" 2>&1); then echo OK; \
	  else echo FAIL; echo "$$out" | tail -15; fail=1; fi; \
	done; exit $$fail

# Fails on the first non-zero exit and reports whether the Catala side
# actually ran: a script that only printed its last line used to hide both.
conformance:
	@fail=0; for f in rules/*_conformance.py; do \
	  printf "%-52s " "$$(basename $$f)"; \
	  out=$$(python3 "$$f" 2>&1); rc=$$?; \
	  if echo "$$out" | grep -q "CATALA SKIP"; then cat="catala SKIPPED"; else cat="catala ran"; fi; \
	  if [ $$rc -ne 0 ]; then echo "FAIL ($$cat)"; echo "$$out" | tail -15; fail=1; \
	  else echo "OK ($$cat)"; fi; \
	done; exit $$fail

trace-tests:
	@fail=0; for f in spike/trace-*/evaluate.py; do \
	  printf "%-12s " "$$(dirname $$f | xargs basename)"; \
	  out=$$(python3 "$$f" 2>&1); rc=$$?; \
	  echo "$$out" | tail -1; \
	  if [ $$rc -ne 0 ]; then echo "  ^ exit $$rc"; fail=1; fi; \
	done; exit $$fail

property-tests:
	python3 tests/property_tests.py

guard-tests:
	python3 tests/evaluator_guard_tests.py

differential-tests:
	python3 tests/differential_tests.py

api-tests:
	python3 tests/api_tests.py

corpus-checks:
	python3 scripts/validate_corpus.py
	python3 scripts/check_grading_provenance.py
	python3 scripts/grade_first_pass.py check --run-id 2026-12-23-sonnet-5-6
	python3 scripts/apply_metadata_corrections.py --check
	python3 scripts/build_trace_discrepancies.py --check
	python3 scripts/check_no_raw_tracked.py

drift:
	python3 scripts/check_rule_drift.py --soft

schemas:
	bash scripts/build_rule_schemas.sh

trace-outputs:
	bash scripts/build_trace_outputs.sh
	python3 scripts/build_trace_discrepancies.py

test: typecheck conformance differential-tests trace-tests guard-tests property-tests api-tests corpus-checks

robustness:
	python3 scripts/analyse_robustness.py
	python3 scripts/external_correlate.py
	python3 scripts/analyse_length.py
	@echo
	@echo "Static robustness analyses written to data/robustness/"
	@echo "API-dependent perturbations (require ANTHROPIC_API_KEY):"
	@echo "  python3 scripts/perturbation_test_retest.py"
	@echo "  python3 scripts/perturbation_tribunal_blind.py"
	@echo "  python3 scripts/perturbation_model_size.py"
	@echo "  python3 scripts/perturbation_prompt_rephrase.py"
	@echo "  python3 scripts/sub_rubric_alternative.py"

zenodo-tarball:
	@mkdir -p dist
	@VERSION=$$(date -u +%Y%m%d); \
	tar --exclude='dist/*' --exclude='_build' --exclude='_targets' \
	    --exclude='__pycache__' --exclude='data/raw' --exclude='.venv' \
	    --exclude='.git' --exclude='*.bak' --exclude='.DS_Store' \
	    -czf dist/habeas-protocol-snapshot-$$VERSION.tar.gz \
	    api clients dashboard data db rules spike scripts tests paper.md README.md GRADING_SPEC.md \
	    PREREGISTRATION.md ZENODO.md LICENSE LICENSES CONTRIBUTING.md \
	    SECURITY.md TRADEMARK.md TAKEDOWN.md Makefile Dockerfile \
	    requirements.txt; \
	echo "  → dist/habeas-protocol-snapshot-$$VERSION.tar.gz"
	@echo
	@echo "Next: follow ZENODO.md to deposit and obtain a DOI."

api:
	@echo "Starting stdlib HTTP API at 127.0.0.1:5544"
	@echo "Postgres env first: eval \$$(./scripts/postgres_local.sh env)"
	python3 api/server.py

# The server binds 127.0.0.1 by default, which is unreachable through a
# published container port, so bind 0.0.0.0 inside the container and
# publish on the host's loopback only: the API has no authentication.
api-docker:
	docker build -t habeas .
	docker run --rm -p 127.0.0.1:5544:5544 -e HABEAS_API_HOST=0.0.0.0 habeas \
	  bash -lc 'eval $$(opam env --switch=catala) && python3 api/server.py'

clean:
	rm -rf _build _targets
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type d -name .pytest_cache -prune -exec rm -rf {} +
