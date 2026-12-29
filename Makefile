.PHONY: setup up down logs migrate test coverage lint format seed shell check

setup:
	test -f .env || cp .env.example .env

up: setup
	docker compose up -d --build --wait

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	docker compose exec web python manage.py migrate --noinput

test:
	docker compose exec web pytest --ds=config.settings.test -q

coverage:
	docker compose exec web pytest --ds=config.settings.test --cov=events --cov=config --cov-report=term-missing --cov-report=html

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

seed:
	docker compose exec web python manage.py seed_demo

shell:
	docker compose exec web python manage.py shell

check:
	docker compose exec web python manage.py check
	docker compose exec web python manage.py makemigrations --check --dry-run
