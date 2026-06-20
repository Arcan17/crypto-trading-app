# crypto-trading-app

[![CI](https://github.com/Arcan17/crypto-trading-app/actions/workflows/ci.yml/badge.svg)](https://github.com/Arcan17/crypto-trading-app/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11+-blue.svg)
![Tests](https://img.shields.io/badge/tests-163%20passing-brightgreen.svg)
![Type checked](https://img.shields.io/badge/mypy-checked-blue.svg)
![License](https://img.shields.io/badge/license-MIT-lightgrey.svg)

App modular de trading crypto orientada a **aprender** y **validar** estrategias
antes de arriesgar dinero. El orden es deliberado y no negociable:

> **paper trading → backtesting → análisis de riesgo → (mucho después) live**

> ⚠️ **Esta app NO opera con dinero real.** El modo `live` está bloqueado por
> código (ver `app/config.py`). El trading real recién se evalúa en Fase 9,
> tras meses de paper trading validado. Nada aquí es consejo financiero ni
> promesa de rentabilidad.

---

## ¿Qué demuestra este proyecto?

No es un "bot que gana plata" — es lo contrario, y a propósito. Es un ejercicio de
**validación honesta y disciplina de ingeniería** aplicado a un dominio donde casi
todo el mundo se miente a sí mismo.

- **Honestidad sobre los resultados.** El hallazgo central, documentado abajo: *ninguna
  estrategia le gana al Buy & Hold en retorno crudo.* El valor real del router de
  régimen es **preservar capital** (drawdown ~5% vs ~80% de aguantar). Decir esto en
  voz alta es la diferencia entre invertir y apostar.
- **Metodología de validación seria.** Backtesting sin lookahead, train/test split,
  **walk-forward** (mide overfitting con datos out-of-sample), benchmark Buy & Hold y
  **Calmar** (retorno ajustado por riesgo), validación **multi-activo** y en **bear markets**.
- **Gestión de riesgo primero.** Sizing por % de riesgo, sin apalancamiento (bloqueado
  por código), kill-switch por drawdown, event-risk gate. El modo `live` está **bloqueado
  por diseño**, no por olvido.
- **Software de calidad.** Arquitectura modular, indicadores implementados a mano,
  **163 tests**, CI (ruff + black + mypy + pytest), config fail-fast, auditoría append-only
  de cada decisión. Sin LLM y sin claves API (solo datos públicos).

> Stack: Python 3.11 · pydantic v2 · SQLAlchemy · CCXT · Streamlit · pytest.

---

## Estado: Fases 1-8 completas ✅ + búsqueda de edge y validación

Sistema completo: datos, indicadores, riesgo, paper trading, backtest honesto,
dashboard, semi-automatización, múltiples estrategias, walk-forward y validación
multi-activo. Solo falta Fase 9 (live), bloqueada por diseño.

### Roadmap

| Fase | Qué | Estado |
|---|---|---|
| 1 | Base: config, logging, modelos, auditoría, tests | ✅ |
| 2 | Datos de mercado (OHLCV desde Binance, storage, validación) | ✅ |
| 3 | Indicadores y señales explicables (RSI, EMA, MACD, ATR, VWAP) | ✅ |
| 4 | Gestión de riesgo (sizing, límites, kill-switch, event-risk gate) | ✅ |
| 5 | Paper trading (broker simulado, fees, slippage, reportes) | ✅ |
| 6 | Backtesting (profit factor, drawdown, expectancy, sin lookahead) | ✅ |
| 7 | Dashboard (Streamlit: precio, señales, riesgo, backtest) | ✅ |
| 8 | Semi-automatización (alertas, confirmación, señal vs realidad) | ✅ |
| + | Estrategias (trend, mean-reversion, regime), walk-forward, validación | ✅ |
| 9 | Preparación live (read-only, montos mínimos, confirmación) | 🔒 bloqueada |

---

## Requisitos

- **Python 3.11+** (se usa `StrEnum`, `datetime.UTC`, `tomllib`)
- macOS / Linux

## Instalación

```bash
# Crear entorno con Python 3.11+
python3.11 -m venv .venv
source .venv/bin/activate

# Instalar la app + dependencias de desarrollo
pip install -e ".[dev]"

# Configurar variables de entorno
cp .env.example .env   # ajustá valores si querés; los defaults son seguros
```

## Uso

```bash
python -m app.main      # arranca, valida config, registra evento de auditoría

# Bajar velas reales de Binance, validarlas y guardarlas (idempotente)
python -m app.data.cli --symbol BTC/USDT --timeframe 1h --limit 200 --ticker

# Calcular indicadores sobre las velas guardadas y generar una señal explicable
python -m app.strategies.cli --symbol BTC/USDT --timeframe 1h

# Cadena completa: señal -> decision de riesgo + ejemplo de position sizing
python -m app.risk.cli --symbol BTC/USDT --timeframe 1h

# Demo del broker simulado: trade ganador + perdedor con fees/slippage + reporte
python -m app.broker.cli

# Backtest con train/test split y benchmark vs Buy & Hold (crudo + ajustado por riesgo)
python -m app.backtesting.cli --symbol BTC/USDT --timeframe 1d --strategy regime
#   --strategy: demo | trend | range | regime

# Walk-forward: optimiza por ventanas y valida out-of-sample (adaptación honesta)
python -m app.backtesting.wf_cli --symbol BTC/USDT --timeframe 1d --windows 5

# Aislar una ventana (ej. el bear market 2021-2022)
python -m app.backtesting.cli --strategy regime --timeframe 1d \
    --start 2021-11-01 --end 2022-12-31

# Validación multi-activo (¿robusta o solo funcionó en BTC?)
python -m app.backtesting.validate_cli --strategy regime --timeframe 1d

# Dashboard visual (abre en el navegador, http://localhost:8501)
streamlit run app/dashboard/streamlit_app.py

# Historial largo de varios timeframes (paginado, miles de velas)
python -m app.data.backfill --symbol BTC/USDT --timeframes 1h,4h,1d --candles 3000

# Paper trading en vivo — UNA iteración. Por defecto solo recomienda (no opera).
python -m app.live.cli tick --strategy regime --timeframe 1d
python -m app.live.cli tick --strategy regime --timeframe 1d --auto   # opera en paper
python -m app.live.cli confirm                # confirma la señal pendiente (modo manual)
python -m app.live.cli status                 # cómo va el forward test

# Análisis: ¿las recomendaciones funcionaron? (calibración de confianza)
python -m app.analysis.cli
```

Para alertas por **Telegram**, completá `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`
en el `.env` (ver `app/notify/telegram.py`). Si los dejás vacíos, las alertas
van a la consola.

## Forward test (la validación que importa)

El backtest es el techo; el **forward test** mide la realidad. Dejás el sistema
operando en paper hacia adelante y comparás contra lo que prometía el backtest.

> **¿Cuánto hay que esperar?** No es cuestión de días, sino de *trades*. Hacen falta
> ~30 operaciones para una lectura débil y ~100 para confianza real. La `regime` en 1d
> hace ~4 trades/año por activo → un solo activo tardaría ~8 años. Por eso corremos
> **varios activos en paralelo**: con 4, juntás una muestra seria en ~2 años en vez de 8.

**Multi-activo (recomendado).** Cada símbolo lleva su **propia cuenta paper de $1000**
en su propio archivo de sesión (`data_store/live_session_<SÍMBOLO>.json`). Son
experimentos independientes: así se acumulan trades más rápido y cada activo se compara
contra su propio backtest sin mezclarse.

1. **Automatizá el tick diario** (la `regime` rinde en 1d; la vela diaria cierra a las
   00:00 UTC). Agregá esta línea a tu crontab (`crontab -e`):
   ```cron
   10 0 * * * /ruta/al/proyecto/.venv/bin/python -m app.live.cli tick \
       --strategy regime --symbols BTC/USDT,ETH/USDT,SOL/USDT,BNB/USDT \
       --timeframe 1d --auto >> /ruta/al/proyecto/logs/forward.log 2>&1
   ```
   En macOS: la Mac debe estar despierta a esa hora, y cron puede pedir "Full Disk
   Access". Alternativa simple: corré `make paper-multi-auto` a mano una vez por día.
2. **Revisá el avance** cada tanto:
   ```bash
   make paper-status      # por activo + portfolio combinado (días, equity, drawdown)
   ```
3. **Empezar de cero** (resetea capital y fecha de inicio de todas las cuentas):
   ```bash
   rm -f data_store/live_session_*.json
   ```
4. **Comparación honesta:** tras semanas/meses, ¿el retorno y el drawdown reales se
   parecen al backtest, o son peores? Esa es la prueba final — y siempre sin dinero real.

### Atajos con make

```bash
make install     # crea el venv e instala todo
make check       # lint + formato + tipos + tests (igual que la CI)
make fetch       # baja datos recientes
make backfill    # historial largo multi-timeframe
make backtest    # corre el backtest
make dashboard   # abre el dashboard
make paper            # forward test 1 activo: un tick (solo recomienda)
make paper-auto       # forward test 1 activo: un tick que opera en paper (cron)
make paper-multi      # forward test multi-activo: un tick por activo (recomienda)
make paper-multi-auto # forward test multi-activo: opera en paper (para el cron)
make paper-status     # cómo va el forward test (por activo + portfolio)
```

## Estrategias y hallazgos

Las estrategias incluidas son para **aprender y validar el framework**, no
recomendaciones. Lo medido honestamente sobre BTC (`--strategy`):

- `demo` (pullback RSI/EMA): **sin edge** (profit factor < 1).
- `range` (mean-reversion): para regímenes laterales (la usa el router).
- `trend` (Donchian trend-following): pierde en 1h/4h; en 1d da +139% pero **no le
  gana a Buy & Hold en retorno crudo** (+791%).
- `regime` (router por ADX: tendencia→trend, rango→mean-reversion, gris→FLAT):
  en 1d da +71% con drawdown de **5%** vs **77%** del Buy & Hold. En retorno crudo
  pierde contra B&H, pero **ajustado por riesgo (Calmar) lo SUPERA** en train y test.

**Conclusión honesta:** ninguna estrategia "le gana al toro" en retorno crudo.
Pero el `regime`, validado en **4 activos** (BTC/ETH/SOL/BNB) y en el **bear market
2021-2022**, mostró algo consistente y real: **preservación de capital**. Drawdown
de ~5% en todos los activos vs 76-96% del Buy & Hold, y en el bear de BTC perdió
−0.8% mientras aguantar perdía −73%. No maximiza retorno; **reduce el riesgo
dramáticamente**. Es un overlay de gestión de riesgo robusto, no un edge de retorno.

**Regla de oro:** una estrategia solo sirve si supera al Buy & Hold **ajustando
por riesgo** (Calmar = retorno / drawdown máximo). El backtest muestra ambos
benchmarks en cada corrida.

## Calidad

- **Tests:** pytest (163 tests, ~75% de cobertura). `make coverage` para el detalle.
- **Lint/formato:** ruff + black.
- **Tipos:** mypy (sin errores en `app/`).
- **CI:** GitHub Actions corre lint + formato + tipos + tests en cada push (`.github/workflows/ci.yml`).

El event-risk gate lee eventos de alto impacto de `app/news/economic_calendar.json`
(FOMC, CPI, etc.). Es un archivo editable; más adelante puede reemplazarse por un
adaptador de API real implementando la interfaz `EventCalendar`.

---

## Arquitectura

Tres capas conectadas por modelos de dominio tipados (Pydantic):

```
Presentación   →  dashboard / CLI / API   (Fase 7+)
Lógica         →  estrategias · riesgo · broker · backtest · auditoría
Datos          →  exchange (CCXT) · storage (SQLite) · validación OHLCV
```

### Estructura

```
app/
  config.py            # Settings validados (Pydantic). BLOQUEA modo live.
  main.py              # Entrypoint
  models/              # Candle, Signal, Trade (tipados + invariantes)
  logs/
    setup.py           # Logging a consola + archivo
    decision_logger.py # AUDITORÍA INTERNA (JSONL append-only)
  exchanges/ data/ indicators/ strategies/
  risk/ broker/ backtesting/ dashboard/ audit/   # se llenan por fase
tests/
```

## Principios de diseño

1. **Preservar capital primero.** El risk manager va antes que cualquier estrategia.
2. **Fail-fast en config.** Un valor inválido detiene el arranque, no se opera con basura.
3. **Todo se audita.** Cada decisión (operar o NO) se registra con su razonamiento.
4. **Costos desde el día uno.** Fees y slippage están en el modelo `Trade`; un
   backtest sin ellos miente.
5. **Sin lookahead.** En backtest, la señal de la vela `i` sólo usa datos hasta `i-1`.

## Conceptos de trading (glosario que crece por fase)

- **OHLCV**: Open/High/Low/Close/Volume — resumen de un intervalo de precio.
- **Slippage**: diferencia entre el precio que querías y el que ejecutaste.
- **Fees**: comisión del exchange por operar. Sólo importa el PnL neto (post-fees).
- **R:R (risk/reward)**: cuánto apuntás a ganar por cada unidad que arriesgás.
- **Drawdown**: caída máxima desde un pico de capital — la métrica más honesta de riesgo.
- **Expectancy**: ganancia esperada por trade. Si no es positiva, no hay edge.
