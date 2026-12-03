.PHONY: up down logs lint typecheck test frontend-lint frontend-build data evals clean

PYTHON ?= python

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

lint:
	ruff check --config backend/pyproject.toml backend data/synthetic && ruff format --config backend/pyproject.toml --check backend data/synthetic

typecheck:
	mypy --config-file backend/pyproject.toml backend/app data/synthetic/generator

test:
	pytest -c backend/pyproject.toml backend/tests

frontend-lint:
	cd frontend && npm run lint

frontend-build:
	cd frontend && npm run build

data:
	$(PYTHON) -m data.synthetic.generator.cli --seed 42 --chains 200 --out data/synthetic/output

evals:
	$(PYTHON) -m evals.run_ablations --data-dir data/synthetic/output --split val --out evals/results

clean:
	rm -rf backend/.pytest_cache backend/.mypy_cache backend/.ruff_cache data/synthetic/output
