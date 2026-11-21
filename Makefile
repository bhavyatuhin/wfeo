.PHONY: setup backend frontend test test-backend test-frontend lint

setup:
	cd backend && uv sync
	cd frontend && npm install

backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test: test-backend test-frontend

test-backend:
	cd backend && uv run pytest

test-frontend:
	cd frontend && npm run typecheck && npm test

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
