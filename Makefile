.PHONY: check dev

dev:
	docker compose -f compose.yml -f compose.dev.yml up --build

check:
	@echo "==> Checking repository structure..."
	@for f in README.md AGENTS.md .gitignore context/architecture.md context/project_plan.md; do \
		if [ ! -f "$$f" ]; then \
			echo "ERROR: Missing required file: $$f"; \
			exit 1; \
		fi; \
	done
	@echo "==> Checking for tracked secrets..."
	@git ls-files -z | python3 -c 'import os, sys; paths = sys.stdin.buffer.read().split(b"\0"); bad = [os.fsdecode(p) for p in paths if p and ((os.path.basename(p) == b".env" or os.path.basename(p).startswith(b".env.")) and os.path.basename(p) != b".env.example" or p.endswith((b".key", b".pem")) or os.path.basename(p) == b"credentials.json")]; [print("ERROR: tracked secret file:", p) for p in bad]; sys.exit(bool(bad))'
	@if command -v gitleaks >/dev/null 2>&1; then gitleaks detect --source . --no-banner --redact; else echo "WARN: gitleaks not installed, skipping secret scan"; fi
	@echo "==> Running backend checks..."
	@cd backend && uv run ruff check . && uv run mypy . && uv run lint-imports && uv run pytest && uv run python -m scripts.run_evals --compare ../evals/baseline.json
	@echo "==> Running frontend checks..."
	@cd frontend && npm run typecheck && npm run lint && npm run lint:arch && npm run test
	@echo "✓ All checks passed."
