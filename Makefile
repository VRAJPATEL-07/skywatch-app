.PHONY: up down down-clean logs peek test lint

up: ## Start the complete stack in the background
	docker compose up --build -d

down: ## Stop the stack and preserve volumes
	docker compose down

# WARNING: Destructive. This permanently removes Compose-managed volumes,
# including PostgreSQL database data.
down-clean: ## DANGEROUS: permanently remove Compose-managed volumes and data
	docker compose down -v

logs: ## Follow logs
	docker compose logs -f

peek: ## Show stream size and the 3 newest entries
	docker compose exec redis redis-cli XLEN skywatch:events
	docker compose exec redis redis-cli XREVRANGE skywatch:events + - COUNT 3

test: ## Run unit tests (add each new service here as it appears)
	cd services/ingestor && python -m pytest -q
	cd services/processor && python -m pytest -q
	cd services/api && python -m pytest -q

lint: ## Lint all services
	cd services/ingestor && ruff check .
	cd services/processor && ruff check .
	cd services/api && ruff check .
