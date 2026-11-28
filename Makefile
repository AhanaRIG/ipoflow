# Shortcuts. On Windows without make, just copy the commands into a terminal.
.PHONY: up down test lint seed load

up:
	docker compose up --build

down:
	docker compose down -v

test:
	pytest -q

lint:
	ruff check .

seed:
	python scripts/seed_ipo.py

load:
	locust -f loadtest/locustfile.py --host http://localhost:8000
