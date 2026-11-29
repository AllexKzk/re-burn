.PHONY: check

check:
	@echo "==> Checking repository structure..."
	@for f in README.md AGENTS.md .gitignore context/architecture.md context/project_plan.md; do \
		if [ ! -f "$$f" ]; then \
			echo "ERROR: Missing required file: $$f"; \
			exit 1; \
		fi; \
	done
	@echo "==> Checking for tracked secrets..."
	@if git ls-files --error-unmatch .env >/dev/null 2>&1; then \
		echo "ERROR: .env file is tracked by git. Remove it with 'git rm --cached .env'."; \
		exit 1; \
	fi
	@if [ -d backend ]; then \
		echo "==> Running backend checks..."; \
		cd backend && uv run ruff check . && uv run mypy . && uv run pytest; \
	else \
		echo "==> Skipping backend checks (backend/ not scaffolded yet)"; \
	fi
	@if [ -d frontend ]; then \
		echo "==> Running frontend checks..."; \
		cd frontend && npm run typecheck && npm run lint && npm run test; \
	else \
		echo "==> Skipping frontend checks (frontend/ not scaffolded yet)"; \
	fi
	@echo "✓ All checks passed."
