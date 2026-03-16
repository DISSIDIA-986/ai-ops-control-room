.PHONY: dev dev-stop dev-status dev-backend dev-frontend seed test clean

# Start both backend + frontend (managed via scripts/dev.sh)
dev:
	@./scripts/dev.sh start

# Stop both services
dev-stop:
	@./scripts/dev.sh stop

# Show service status
dev-status:
	@./scripts/dev.sh status

# Start backend only
dev-backend:
	python -m uvicorn backend.app.main:app --reload --port 8741

# Start frontend only
dev-frontend:
	cd frontend && pnpm dev

# Reset DB and seed with demo data
seed:
	python -m backend.seed_data

# Run all backend tests
test:
	python -m pytest backend/tests/ -v

# Clean build artifacts
clean:
	rm -f app.db
	rm -rf frontend/dist
	rm -rf frontend/node_modules/.vite
	rm -rf .pids
