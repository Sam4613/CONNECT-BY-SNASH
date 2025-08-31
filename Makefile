# Makefile for Connect by Snash Framework
# Provides convenient commands for development, testing, and deployment

.PHONY: help install install-dev install-test clean test test-unit test-integration test-performance test-security test-all coverage lint format security-scan build run dev docs deploy

# Default target
help:
	@echo "Connect by Snash Framework - Development Commands"
	@echo "================================================="
	@echo ""
	@echo "Installation:"
	@echo "  install          Install production dependencies"
	@echo "  install-dev      Install development dependencies"
	@echo "  install-test     Install testing dependencies"
	@echo "  install-all      Install all dependencies"
	@echo ""
	@echo "Testing:"
	@echo "  test             Run all tests with coverage"
	@echo "  test-unit        Run unit tests only"
	@echo "  test-integration Run integration tests only"
	@echo "  test-performance Run performance tests only"
	@echo "  test-security    Run security tests only"
	@echo "  test-fast        Run tests without coverage (faster)"
	@echo "  test-parallel    Run tests in parallel"
	@echo "  coverage         Generate coverage report"
	@echo ""
	@echo "Code Quality:"
	@echo "  lint             Run all linting checks"
	@echo "  format           Format code with black and isort"
	@echo "  format-check     Check code formatting without changes"
	@echo "  type-check       Run type checking with mypy"
	@echo "  security-scan    Run security vulnerability scan"
	@echo "  quality-check    Run all quality checks"
	@echo ""
	@echo "Development:"
	@echo "  clean            Clean build artifacts and cache"
	@echo "  build            Build the application"
	@echo "  run              Run the application"
	@echo "  dev              Run in development mode with auto-reload"
	@echo "  shell            Start interactive Python shell"
	@echo ""
	@echo "Documentation:"
	@echo "  docs             Generate documentation"
	@echo "  docs-serve       Serve documentation locally"
	@echo ""
	@echo "Deployment:"
	@echo "  docker-build     Build Docker image"
	@echo "  docker-run       Run Docker container"
	@echo "  deploy           Deploy to production"
	@echo ""

# Installation targets
install:
	@echo "📦 Installing production dependencies..."
	pip install -r requirements.txt

install-dev:
	@echo "🛠️  Installing development dependencies..."
	pip install -r requirements-dev.txt

install-test:
	@echo "🧪 Installing testing dependencies..."
	pip install -r requirements-test.txt

install-all: install install-dev install-test
	@echo "✅ All dependencies installed"

# Testing targets
test:
	@echo "🚀 Running all tests with coverage..."
	python run_tests.py --verbose

test-unit:
	@echo "🧪 Running unit tests..."
	python run_tests.py --suites unit --verbose

test-integration:
	@echo "🔗 Running integration tests..."
	python run_tests.py --suites integration --verbose

test-performance:
	@echo "⚡ Running performance tests..."
	python run_tests.py --suites performance --verbose

test-security:
	@echo "🔒 Running security tests..."
	python run_tests.py --suites security --verbose

test-fast:
	@echo "⚡ Running tests without coverage (fast mode)..."
	pytest tests/ -v --tb=short -x

test-parallel:
	@echo "🚀 Running tests in parallel..."
	pytest tests/ -v --tb=short -n auto

test-ci:
	@echo "🤖 Running tests in CI mode..."
	python run_tests.py --ci

coverage:
	@echo "📊 Generating coverage report..."
	coverage report --show-missing
	coverage html -d test_reports/coverage/html
	@echo "📄 Coverage report generated in test_reports/coverage/html/"

# Code quality targets
lint:
	@echo "📝 Running linting checks..."
	flake8 backend/ tests/ --max-line-length=120 --exclude=__pycache__,migrations
	@echo "✅ Linting completed"

format:
	@echo "🎨 Formatting code..."
	black backend/ tests/ --line-length=120
	isort backend/ tests/ --profile=black
	@echo "✅ Code formatted"

format-check:
	@echo "🔍 Checking code formatting..."
	black backend/ tests/ --check --diff --line-length=120
	isort backend/ tests/ --check-only --diff --profile=black

type-check:
	@echo "🔍 Running type checks..."
	mypy backend/ --ignore-missing-imports --strict-optional

security-scan:
	@echo "🔒 Running security vulnerability scan..."
	bandit -r backend/ -f json -o test_reports/security_scan.json
	safety check --json --output test_reports/safety_report.json
	@echo "🛡️  Security scan completed"

quality-check: lint format-check type-check security-scan
	@echo "✅ All quality checks completed"

# Development targets
clean:
	@echo "🧹 Cleaning build artifacts and cache..."
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type f -name ".coverage" -delete
	rm -rf build/
	rm -rf dist/
	rm -rf test_reports/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf htmlcov/
	@echo "✅ Cleanup completed"

build:
	@echo "🏗️  Building application..."
	python setup.py build

run:
	@echo "🚀 Starting Connect by Snash..."
	python -m backend.main

dev:
	@echo "🛠️  Starting development server with auto-reload..."
	python -m backend.main --dev --reload

shell:
	@echo "🐍 Starting interactive Python shell..."
	python -c "import sys; sys.path.insert(0, '.'); from backend import *; print('Connect by Snash shell ready!')"

# Documentation targets
docs:
	@echo "📚 Generating documentation..."
	sphinx-build -b html docs/ docs/_build/html
	@echo "📄 Documentation generated in docs/_build/html/"

docs-serve:
	@echo "🌐 Serving documentation locally..."
	python -m http.server 8080 --directory docs/_build/html

# Docker targets
docker-build:
	@echo "🐳 Building Docker image..."
	docker build -t connect-by-snash:latest .

docker-run:
	@echo "🐳 Running Docker container..."
	docker run -p 8000:8000 connect-by-snash:latest

docker-dev:
	@echo "🐳 Running Docker container in development mode..."
	docker run -p 8000:8000 -v $(PWD):/app connect-by-snash:latest

# Database targets
db-init:
	@echo "🗄️  Initializing database..."
	python -m backend.database.init_db

db-migrate:
	@echo "🗄️  Running database migrations..."
	alembic upgrade head

db-reset:
	@echo "🗄️  Resetting database..."
	python -m backend.database.reset_db

# Deployment targets
deploy-staging:
	@echo "🚀 Deploying to staging environment..."
	# Add staging deployment commands here
	@echo "⚠️  Staging deployment not configured"

deploy-production:
	@echo "🚀 Deploying to production environment..."
	# Add production deployment commands here
	@echo "⚠️  Production deployment not configured"

deploy: deploy-production

# Performance and monitoring targets
performance-profile:
	@echo "📊 Running performance profiling..."
	python -m cProfile -o profile_results.prof -m backend.main
	python -c "import pstats; p = pstats.Stats('profile_results.prof'); p.sort_stats('cumulative'); p.print_stats(20)"

load-test:
	@echo "⚡ Running load tests..."
	locust -f tests/performance/load_tests.py --host=http://localhost:8000

# Maintenance targets
update-deps:
	@echo "📦 Updating dependencies..."
	pip list --outdated --format=freeze | grep -v '^\-e' | cut -d = -f 1 | xargs -n1 pip install -U
	pip freeze > requirements.txt

check-deps:
	@echo "🔍 Checking for dependency vulnerabilities..."
	safety check

backup-db:
	@echo "💾 Creating database backup..."
	python -m backend.database.backup

restore-db:
	@echo "🔄 Restoring database from backup..."
	python -m backend.database.restore

# Git hooks and pre-commit
install-hooks:
	@echo "🪝 Installing git hooks..."
	pre-commit install

run-hooks:
	@echo "🪝 Running pre-commit hooks..."
	pre-commit run --all-files

# Environment setup
setup-env:
	@echo "🌍 Setting up development environment..."
	cp .env.example .env
	@echo "📝 Please edit .env file with your configuration"

check-env:
	@echo "🔍 Checking environment configuration..."
	python -c "from backend.config import settings; print('✅ Environment configuration is valid')"

# All-in-one targets
setup: install-all setup-env db-init install-hooks
	@echo "🎉 Development environment setup completed!"

ci: install-test quality-check test-ci
	@echo "🤖 CI pipeline completed"

full-test: clean install-test quality-check test coverage
	@echo "🎯 Full test suite completed"

# Help for specific categories
help-test:
	@echo "Testing Commands:"
	@echo "  test             - Run all tests with coverage"
	@echo "  test-unit        - Run unit tests only"
	@echo "  test-integration - Run integration tests only"
	@echo "  test-performance - Run performance tests only"
	@echo "  test-security    - Run security tests only"
	@echo "  test-fast        - Run tests without coverage"
	@echo "  test-parallel    - Run tests in parallel"
	@echo "  coverage         - Generate coverage report"

help-quality:
	@echo "Code Quality Commands:"
	@echo "  lint             - Run linting checks"
	@echo "  format           - Format code"
	@echo "  format-check     - Check formatting"
	@echo "  type-check       - Run type checking"
	@echo "  security-scan    - Run security scan"
	@echo "  quality-check    - Run all quality checks"

help-dev:
	@echo "Development Commands:"
	@echo "  run              - Run application"
	@echo "  dev              - Run in development mode"
	@echo "  shell            - Interactive Python shell"
	@echo "  build            - Build application"
	@echo "  clean            - Clean artifacts"