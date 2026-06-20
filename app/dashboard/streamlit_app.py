"""Dashboard de la app de trading (Streamlit).

Capa de presentacion delgada: toda la logica vive en presenter.py. Aca solo
pintamos. Muestra precio, señal explicable, riesgo, event-gate, backtest, trades
y el estado del bot. SOLO LECTURA: el dashboard no opera nada.

Ejecutar:
    streamlit run app/dashboard/streamlit_app.py
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import plotly.graph_objects as go
import streamlit as st

from app.backtesting.split import split_candles
from app.config import get_settings
from app.dashboard.presenter import (
    equity_dataframe,
    evaluate_now,
    price_dataframe,
    run_backtest,
)
from app.data.storage import CandleRepository
from app.news.static_calendar import StaticEventCalendar

st.set_page_config(page_title="Crypto Trading App", page_icon="📈", layout="wide")


@st.cache_data(ttl=60)
def _load_candles(symbol: str, timeframe: str):
    settings = get_settings()
    repo = CandleRepository(settings.database_url)
    return repo.get_candles(symbol, timeframe)


def _fetch_data(symbol: str, timeframe: str, limit: int = 1000) -> None:
    """Baja datos frescos de Binance y los guarda (usado por el boton del sidebar)."""
    from app.data.market_data import MarketDataService
    from app.exchanges.binance import BinanceExchange

    settings = get_settings()
    service = MarketDataService(
        exchange=BinanceExchange(),
        repository=CandleRepository(settings.database_url),
    )
    service.update_ohlcv(symbol, timeframe, limit=limit)


def _safety_banner(settings) -> None:
    if settings.is_paper:
        st.success("🟢 MODO PAPER — sin dinero real. El modo live está bloqueado por código.")
    else:
        st.error("MODO LIVE — esto no debería pasar (bloqueado por config).")


def _sidebar(settings):
    st.sidebar.header("⚙️ Configuración")
    symbol = st.sidebar.text_input("Símbolo", value=settings.base_symbol)
    timeframe = st.sidebar.selectbox(
        "Timeframe",
        ["1m", "5m", "15m", "30m", "1h", "4h", "1d"],
        index=4,
    )
    st.sidebar.markdown("---")
    if st.sidebar.button("🔄 Actualizar datos desde Binance"):
        with st.spinner(f"Bajando {symbol} {timeframe}..."):
            try:
                _fetch_data(symbol, timeframe)
                _load_candles.clear()  # invalidar cache
                st.sidebar.success("Datos actualizados.")
            except Exception as exc:  # noqa: BLE001 — mostrar cualquier fallo de red al usuario
                st.sidebar.error(f"No se pudo actualizar: {exc}")

    st.sidebar.markdown("---")
    st.sidebar.subheader("Parámetros de riesgo")
    st.sidebar.write(f"Capital: **{settings.paper_starting_balance:.0f}** USDT")
    st.sidebar.write(f"Riesgo/trade: **{settings.risk_per_trade * 100:.1f}%**")
    st.sidebar.write(f"Pérdida diaria máx: **{settings.max_daily_loss * 100:.1f}%**")
    st.sidebar.write(f"Trades/día máx: **{settings.max_trades_per_day}**")
    st.sidebar.write(f"Kill-switch DD: **{settings.kill_switch_drawdown * 100:.0f}%**")
    st.sidebar.write(f"Event-gate: **±{settings.event_block_minutes} min**")
    st.sidebar.write(f"Fees: **{settings.taker_fee * 100:.2f}%**")
    st.sidebar.write(f"Slippage: **{settings.slippage_pct * 100:.3f}%**")
    return symbol, timeframe


def _tab_mercado(candles, symbol, timeframe):
    st.subheader(f"Precio — {symbol} {timeframe}")
    if not candles:
        st.warning(
            f"No hay velas de {symbol} {timeframe} en la base. Bajá datos con: "
            f"`python -m app.data.cli --symbol {symbol} --timeframe {timeframe}`"
        )
        return
    df = price_dataframe(candles)

    fig = go.Figure()
    fig.add_trace(
        go.Candlestick(
            x=df["timestamp"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="precio",
        )
    )
    fig.add_trace(go.Scatter(x=df["timestamp"], y=df["ema21"], name="EMA21", line=dict(width=1)))
    fig.add_trace(go.Scatter(x=df["timestamp"], y=df["ema50"], name="EMA50", line=dict(width=1)))
    fig.update_layout(height=450, xaxis_rangeslider_visible=False, margin=dict(t=20, b=20))
    st.plotly_chart(fig, use_container_width=True)

    c1, c2, c3 = st.columns(3)
    c1.metric("Último precio", f"{df['close'].iloc[-1]:,.2f}")
    rsi_val = df["rsi"].iloc[-1]
    c2.metric("RSI(14)", f"{rsi_val:.1f}" if rsi_val is not None else "—")
    c3.metric("Velas", f"{len(candles)}")


def _tab_señal(settings, candles, symbol, timeframe):
    st.subheader("Señal explicable + decisión de riesgo")
    if len(candles) < 60:
        st.warning("Pocas velas para generar señal (mín. ~60).")
        return

    calendar = StaticEventCalendar(settings.economic_calendar_path)
    snap, signal, decision = evaluate_now(settings, candles, symbol, timeframe, calendar)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Señal**")
        st.write(f"Dirección: **{signal.direction.value.upper()}**")
        st.write(f"Confianza: **{signal.confianza}**")
        if signal.is_actionable:
            st.write(
                f"Entrada: {signal.entry_price} | SL: {signal.stop_loss} | TP: {signal.take_profit}"
            )
            st.write(f"R:R: {signal.risk_reward}")
        st.markdown("**Por qué SÍ**")
        for r in signal.por_que_si or ["(ninguna)"]:
            st.write(f"✅ {r}")
        st.markdown("**Por qué NO**")
        for r in signal.por_que_no or ["(ninguna)"]:
            st.write(f"⛔ {r}")
        if signal.invalidacion:
            st.caption(f"Invalidación: {signal.invalidacion}")

    with c2:
        st.markdown("**Decisión de riesgo**")
        if decision.approved:
            st.success(f"APROBADA — cantidad {decision.quantity:.6f}")
        else:
            st.info("RECHAZADA / no operar")
        for r in decision.reasons:
            st.write(f"• {r}")

        st.markdown("**Event-risk gate (próximos eventos)**")
        ahora = datetime.now(UTC)
        proximos = [e for e in calendar.all_events() if e.timestamp >= ahora - timedelta(days=1)][
            :5
        ]
        if proximos:
            for e in proximos:
                st.write(f"📅 {e.timestamp:%Y-%m-%d %H:%M} — {e.name} ({e.impact.value})")
        else:
            st.caption("Sin eventos próximos en el calendario.")

    st.caption(
        "⚠️ La estrategia demo NO tiene edge validado (ver backtest). Solo ilustra el mecanismo."
    )


def _tab_backtest(settings, candles, symbol, timeframe):
    st.subheader("Backtest")
    if len(candles) < 80:
        st.warning("Pocas velas para backtest (mín. ~80).")
        return

    res = run_backtest(settings, candles, symbol, timeframe)
    m = res.metrics

    cols = st.columns(4)
    cols[0].metric("Trades", m.n_trades)
    cols[1].metric("Win rate", f"{m.win_rate * 100:.1f}%")
    cols[2].metric("Retorno", f"{m.return_pct * 100:+.2f}%")
    cols[3].metric("Profit factor", f"{m.profit_factor:.2f}")
    cols2 = st.columns(4)
    cols2[0].metric("Expectancy", f"{m.expectancy:+.2f}")
    cols2[1].metric("Max drawdown", f"{m.max_drawdown * 100:.1f}%")
    cols2[2].metric("Racha pérdidas", m.max_losing_streak)
    cols2[3].metric("Sharpe~", f"{m.sharpe:.2f}")

    if m.n_trades > 0:
        eq = equity_dataframe(res)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=eq["trade"], y=eq["equity"], name="equity", fill="tozeroy"))
        fig.add_hline(y=res.starting_balance, line_dash="dash", line_color="gray")
        fig.update_layout(
            height=300, margin=dict(t=20, b=20), xaxis_title="trade #", yaxis_title="equity (USDT)"
        )
        st.plotly_chart(fig, use_container_width=True)

        # Train / test
        train, test = split_candles(candles, 0.7)
        rt = run_backtest(settings, train, symbol, timeframe)
        rte = run_backtest(settings, test, symbol, timeframe)
        st.markdown("**Train vs Test (anti-overfitting)**")
        cc = st.columns(2)
        cc[0].metric("Train (in-sample)", f"{rt.metrics.return_pct * 100:+.2f}%")
        cc[1].metric("Test (out-of-sample)", f"{rte.metrics.return_pct * 100:+.2f}%")

    if m.net_pnl < 0:
        st.error(
            "Esta estrategia PIERDE en backtest (profit factor < 1). "
            "Resultado honesto: no tiene edge. No operar."
        )


def _tab_estado(settings):
    st.subheader("Estado del bot")
    c1, c2, c3 = st.columns(3)
    c1.metric("Modo", settings.trading_mode.value.upper())
    c2.metric("Kill-switch", "OK (inactivo)")
    c3.metric("Exchange", settings.exchange_id)
    st.json(settings.redacted())


def main() -> None:
    settings = get_settings()
    st.title("📈 Crypto Trading App — Dashboard")
    _safety_banner(settings)
    symbol, timeframe = _sidebar(settings)
    candles = _load_candles(symbol, timeframe)

    t1, t2, t3, t4 = st.tabs(["Mercado", "Señal & Riesgo", "Backtest", "Estado"])
    with t1:
        _tab_mercado(candles, symbol, timeframe)
    with t2:
        _tab_señal(settings, candles, symbol, timeframe)
    with t3:
        _tab_backtest(settings, candles, symbol, timeframe)
    with t4:
        _tab_estado(settings)


main()
