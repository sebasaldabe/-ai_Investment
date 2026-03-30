"""
Price fetcher — obtiene precios via yfinance.
Los bonos ARG (tipo "bono_arg") se skipean sin error.
"""
import json
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import yfinance as yf

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

TZ = ZoneInfo("America/Argentina/Buenos_Aires")
PORTFOLIO_PATH = Path(__file__).parent.parent / "portfolio.json"


def load_portfolio() -> dict:
    with open(PORTFOLIO_PATH, encoding="utf-8") as f:
        return json.load(f)


def fetch_price(ticker: str) -> dict | None:
    """Devuelve dict con precio actual o None si falla."""
    try:
        data = yf.Ticker(ticker)
        info = data.fast_info
        price = info.last_price
        prev_close = info.previous_close
        if price is None:
            logger.warning("Sin precio para %s", ticker)
            return None
        change_pct = ((price - prev_close) / prev_close * 100) if prev_close else None
        logger.info("Precio %s: %.2f (%.2f%%)", ticker, price, change_pct or 0)
        return {
            "ticker": ticker,
            "precio": round(price, 4),
            "precio_anterior_cierre": round(prev_close, 4) if prev_close else None,
            "variacion_pct": round(change_pct, 2) if change_pct is not None else None,
            "timestamp": datetime.now(tz=TZ).isoformat(),
        }
    except Exception as exc:
        logger.error("Error fetching %s: %s", ticker, exc)
        return None


def fetch_portfolio_prices() -> dict:
    """
    Itera todas las posiciones del portafolio.
    Skipea bonos ARG. Continúa aunque algún ticker falle.
    """
    portfolio = load_portfolio()
    precios = {}
    skipped = []

    for pos in portfolio["posiciones"]:
        ticker = pos["ticker"]
        tipo = pos.get("tipo")

        if tipo == "bono_arg":
            logger.info("Skipeando bono ARG: %s", ticker)
            skipped.append(ticker)
            continue

        ticker_yf = pos.get("ticker_yfinance", ticker)
        result = fetch_price(ticker_yf)
        if result:
            precios[ticker] = result
        else:
            precios[ticker] = {
                "ticker": ticker,
                "error": "No se pudo obtener precio",
                "timestamp": datetime.now(tz=TZ).isoformat(),
            }

    return {
        "precios": precios,
        "skipped": skipped,
        "timestamp": datetime.now(tz=TZ).isoformat(),
    }


def fetch_watchlist_prices() -> dict:
    """Obtiene precios de toda la watchlist."""
    portfolio = load_portfolio()
    watchlist = portfolio["watchlist"]
    all_tickers = (
        watchlist.get("acciones_usa", [])
        + watchlist.get("crypto", [])
        + watchlist.get("etfs", [])
    )
    # Las acciones ARG (GGAL, BMA, etc.) no tienen ticker directo en yfinance
    # en pesos — se pueden buscar con sufijo .BA para BCBA, pero son CEDEARs
    # en el contexto local. Por ahora solo fetcheamos USA/crypto/etfs.
    acciones_arg = watchlist.get("acciones_arg", [])

    precios = {}
    for ticker in all_tickers:
        result = fetch_price(ticker)
        if result:
            precios[ticker] = result

    return {
        "precios": precios,
        "acciones_arg_skipped": acciones_arg,
        "nota": "Las acciones ARG requieren feed de BYMA/Ambito para precios en ARS",
        "timestamp": datetime.now(tz=TZ).isoformat(),
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="Test de fuentes de datos")
    args = parser.parse_args()

    if args.test:
        logger.setLevel(logging.DEBUG)
        print("\n=== PORTFOLIO ===")
        result = fetch_portfolio_prices()
        for ticker, data in result["precios"].items():
            print(f"  {ticker}: {data}")
        print(f"  Skipped: {result['skipped']}")

        print("\n=== WATCHLIST (sample: NVDA, BTC-USD) ===")
        for t in ["NVDA", "BTC-USD"]:
            r = fetch_price(t)
            print(f"  {t}: {r}")
