# Comandos comunes de la app. Uso: `make <comando>`
# Requiere el venv en .venv (ver README).

PY := .venv/bin/python
SYMBOL ?= BTC/USDT
SYMBOLS ?= BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT
TIMEFRAME ?= 1h

.PHONY: help install test lint format check fetch backfill backtest dashboard run paper clean \
	paper-auto paper-multi paper-multi-auto paper-status confirm review coverage

help:  ## Muestra esta ayuda
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install:  ## Crea el venv (Python 3.11) e instala dependencias
	python3.11 -m venv .venv
	.venv/bin/pip install -q --upgrade pip
	.venv/bin/pip install -q -e ".[dev,dashboard]"
	@echo "Listo. Copia .env.example a .env si aun no lo hiciste."

test:  ## Corre la suite de tests
	$(PY) -m pytest -q

lint:  ## Linting con ruff
	.venv/bin/ruff check app tests

format:  ## Formatea con black y arregla imports con ruff
	.venv/bin/ruff check --fix app tests
	.venv/bin/black app tests

check: lint  ## Verifica lint + formato + tipos + tests (lo que corre la CI)
	.venv/bin/black --check app tests
	.venv/bin/mypy app
	$(PY) -m pytest -q

coverage:  ## Tests con reporte de cobertura
	$(PY) -m pytest --cov=app --cov-report=term-missing -q

fetch:  ## Baja datos recientes (SYMBOL/TIMEFRAME, ej. make fetch TIMEFRAME=4h)
	$(PY) -m app.data.cli --symbol $(SYMBOL) --timeframe $(TIMEFRAME) --limit 1000

backfill:  ## Baja historial largo de varios timeframes
	$(PY) -m app.data.backfill --symbol $(SYMBOL) --timeframes 1h,4h,1d --candles 3000

backtest:  ## Corre el backtest con train/test split
	$(PY) -m app.backtesting.cli --symbol $(SYMBOL) --timeframe $(TIMEFRAME)

paper:  ## Forward test: un tick en paper (regime 1d, solo recomienda)
	$(PY) -m app.live.cli tick --strategy regime --symbol $(SYMBOL) --timeframe 1d

paper-auto:  ## Forward test: un tick que SÍ abre en paper al aprobar (para el cron)
	$(PY) -m app.live.cli tick --strategy regime --symbol $(SYMBOL) --timeframe 1d --auto

paper-multi:  ## Forward test multi-activo: un tick por cada activo (solo recomienda)
	$(PY) -m app.live.cli tick --strategy regime --symbols $(SYMBOLS) --timeframe 1d

paper-multi-auto:  ## Forward test multi-activo: tick que abre en paper (para el cron)
	$(PY) -m app.live.cli tick --strategy regime --symbols $(SYMBOLS) --timeframe 1d --auto

paper-status:  ## Ver cómo va el forward test (días, equity, calibración)
	$(PY) -m app.live.cli status

confirm:  ## Confirma y ejecuta en paper la señal pendiente
	$(PY) -m app.live.cli confirm

review:  ## Análisis señal vs resultado real (calibración de confianza)
	$(PY) -m app.analysis.cli

dashboard:  ## Abre el dashboard en el navegador
	.venv/bin/streamlit run app/dashboard/streamlit_app.py

clean:  ## Borra caches de Python/test
	rm -rf .pytest_cache .ruff_cache **/__pycache__ app/**/__pycache__
