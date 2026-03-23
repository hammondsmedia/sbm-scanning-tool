.PHONY: up down logs migrate makemigration seed test worker-logs dev-api dev-worker install-server install-mobile

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

build:
	docker compose build

migrate:
	cd server && alembic upgrade head

makemigration:
	cd server && alembic revision --autogenerate -m "$(msg)"

seed:
	cd server && python -m app.seed

test:
	cd server && pytest tests/ -v

test-coverage:
	cd server && pytest tests/ -v --cov=app --cov-report=html

worker-logs:
	docker compose logs -f worker

api-logs:
	docker compose logs -f api

dev-api:
	cd server && uvicorn app.main:app --reload --port 8000

dev-worker:
	cd server && celery -A app.workers.celery_app worker --loglevel=info

install-server:
	cd server && pip install -r requirements.txt

install-mobile:
	cd mobile && npm install

mobile-start:
	cd mobile && npx expo start

shell:
	docker compose exec api python

psql:
	docker compose exec postgres psql -U sbm -d sbm
