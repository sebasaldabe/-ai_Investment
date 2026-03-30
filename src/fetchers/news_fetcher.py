"""
News fetcher — parsea feeds RSS de Google News por categoría.
"""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import feedparser

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

TZ = ZoneInfo("America/Argentina/Buenos_Aires")

# Feeds de Google News por categoría
NEWS_FEEDS: dict[str, list[str]] = {
    "mercado_arg": [
        "https://news.google.com/rss/search?q=bolsa+argentina+BYMA&hl=es-419&gl=AR&ceid=AR:es-419",
        "https://news.google.com/rss/search?q=economia+argentina+mercados&hl=es-419&gl=AR&ceid=AR:es-419",
    ],
    "mercado_usa": [
        "https://news.google.com/rss/search?q=NYSE+NASDAQ+S%26P500&hl=en-US&gl=US&ceid=US:en",
        "https://news.google.com/rss/search?q=Federal+Reserve+interest+rates+markets&hl=en-US&gl=US&ceid=US:en",
    ],
    "tecnologia_ai": [
        "https://news.google.com/rss/search?q=artificial+intelligence+stocks+tech+sector&hl=en-US&gl=US&ceid=US:en",
        "https://news.google.com/rss/search?q=NVDA+MSFT+GOOGL+AI+earnings&hl=en-US&gl=US&ceid=US:en",
    ],
    "energia": [
        "https://news.google.com/rss/search?q=energy+sector+oil+stocks+XLE&hl=en-US&gl=US&ceid=US:en",
        "https://news.google.com/rss/search?q=crude+oil+price+energy+ETF&hl=en-US&gl=US&ceid=US:en",
    ],
    "finanzas": [
        "https://news.google.com/rss/search?q=banking+stocks+fintech+JPMorgan&hl=en-US&gl=US&ceid=US:en",
        "https://news.google.com/rss/search?q=XLF+financial+sector+ETF&hl=en-US&gl=US&ceid=US:en",
    ],
    "crypto": [
        "https://news.google.com/rss/search?q=bitcoin+ethereum+crypto+market&hl=en-US&gl=US&ceid=US:en",
        "https://news.google.com/rss/search?q=BTC+ETH+SOL+cryptocurrency&hl=en-US&gl=US&ceid=US:en",
    ],
    "cedears": [
        "https://news.google.com/rss/search?q=CEDEARs+Argentina+acciones&hl=es-419&gl=AR&ceid=AR:es-419",
        "https://news.google.com/rss/search?q=MercadoLibre+MELI+Nu+Holdings+Argentina&hl=es-419&gl=AR&ceid=AR:es-419",
    ],
}

# Tickers extra para búsquedas directas
TICKER_FEEDS: dict[str, str] = {
    "MELI": "https://news.google.com/rss/search?q=MercadoLibre+MELI+stock&hl=en-US&gl=US&ceid=US:en",
    "NU": "https://news.google.com/rss/search?q=Nu+Holdings+NU+stock+fintech&hl=en-US&gl=US&ceid=US:en",
    "XLE": "https://news.google.com/rss/search?q=XLE+energy+ETF+oil+sector&hl=en-US&gl=US&ceid=US:en",
    "NVDA": "https://news.google.com/rss/search?q=NVIDIA+NVDA+stock+AI&hl=en-US&gl=US&ceid=US:en",
    "TSLA": "https://news.google.com/rss/search?q=Tesla+TSLA+stock&hl=en-US&gl=US&ceid=US:en",
    "BTC-USD": "https://news.google.com/rss/search?q=Bitcoin+BTC+price&hl=en-US&gl=US&ceid=US:en",
}

MAX_ITEMS_PER_FEED = 10


def _parse_feed(url: str, categoria: str) -> list[dict]:
    """Parsea un feed RSS y devuelve lista de noticias normalizadas."""
    try:
        feed = feedparser.parse(url)
        items = []
        for entry in feed.entries[:MAX_ITEMS_PER_FEED]:
            items.append({
                "titulo": entry.get("title", ""),
                "resumen": entry.get("summary", ""),
                "url": entry.get("link", ""),
                "fecha_publicacion": entry.get("published", ""),
                "fuente": entry.get("source", {}).get("title", "Google News"),
                "categoria": categoria,
                "timestamp_fetch": datetime.now(tz=TZ).isoformat(),
            })
        logger.info("Feed '%s': %d noticias obtenidas", categoria, len(items))
        return items
    except Exception as exc:
        logger.error("Error parseando feed '%s' (%s): %s", categoria, url, exc)
        return []


def fetch_all_news() -> dict:
    """Obtiene noticias de todas las categorías configuradas."""
    resultado = {}
    total = 0

    for categoria, urls in NEWS_FEEDS.items():
        noticias = []
        for url in urls:
            noticias.extend(_parse_feed(url, categoria))
        # Deduplicar por URL
        seen = set()
        unicas = []
        for n in noticias:
            if n["url"] not in seen:
                seen.add(n["url"])
                unicas.append(n)
        resultado[categoria] = unicas
        total += len(unicas)

    logger.info("Total noticias obtenidas: %d en %d categorías", total, len(resultado))
    return {
        "noticias": resultado,
        "total": total,
        "timestamp": datetime.now(tz=TZ).isoformat(),
    }


def fetch_news_by_ticker(ticker: str) -> dict:
    """Obtiene noticias específicas para un ticker."""
    ticker_upper = ticker.upper()
    if ticker_upper not in TICKER_FEEDS:
        return {
            "ticker": ticker_upper,
            "noticias": [],
            "error": f"No hay feed configurado para {ticker_upper}",
            "tickers_disponibles": list(TICKER_FEEDS.keys()),
            "timestamp": datetime.now(tz=TZ).isoformat(),
        }

    url = TICKER_FEEDS[ticker_upper]
    noticias = _parse_feed(url, f"ticker_{ticker_upper}")
    return {
        "ticker": ticker_upper,
        "noticias": noticias,
        "total": len(noticias),
        "timestamp": datetime.now(tz=TZ).isoformat(),
    }


def fetch_news_by_categoria(categoria: str) -> dict:
    """Obtiene noticias de una categoría específica."""
    if categoria not in NEWS_FEEDS:
        return {
            "categoria": categoria,
            "noticias": [],
            "error": f"Categoría '{categoria}' no encontrada",
            "categorias_disponibles": list(NEWS_FEEDS.keys()),
            "timestamp": datetime.now(tz=TZ).isoformat(),
        }

    urls = NEWS_FEEDS[categoria]
    noticias = []
    for url in urls:
        noticias.extend(_parse_feed(url, categoria))

    seen = set()
    unicas = [n for n in noticias if not (n["url"] in seen or seen.add(n["url"]))]

    return {
        "categoria": categoria,
        "noticias": unicas,
        "total": len(unicas),
        "timestamp": datetime.now(tz=TZ).isoformat(),
    }
