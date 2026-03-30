"""
News filter — filtra y clasifica noticias por relevancia al portafolio.
- filter_news():      clasificación rápida por keywords (sin API, gratis)
- filtrar_noticias(): clasificación semántica via Claude Haiku (un solo llamado)
  System prompt = agent news-monitor (.claude/agents/news-monitor.md)
"""
import json
import logging
import os
import re
from pathlib import Path

import anthropic
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

PORTFOLIO_PATH = Path(__file__).parent.parent / "portfolio.json"
MODEL_FILTER = "claude-haiku-4-5-20251001"

URGENCY_KEYWORDS = [
    "crash", "colapso", "quiebra", "bankruptcy", "default",
    "caída", "derrumbe", "desplome", "crisis", "emergencia",
    "halt", "circuit breaker", "suspended", "fraud", "fraude",
    "investigation", "investigación", "SEC", "regulador",
]

OPPORTUNITY_KEYWORDS = [
    "record", "máximo histórico", "all-time high", "rally",
    "supera expectativas", "beats estimates", "upgrade",
    "strong buy", "outperform", "upside", "breakthrough",
    "deal", "acquisition", "adquisición", "merger",
]

# System prompt del agent news-monitor
NEWS_MONITOR_SYSTEM = """Filtrás noticias financieras. Tu único output es un array JSON.
Cada elemento del array corresponde a una noticia del input y tiene exactamente estas claves:
  - "titulo": string (el título original)
  - "relevante": bool (true si afecta algún activo del portafolio/watchlist)
  - "activos_afectados": array de strings con los tickers afectados (vacío si ninguno)
  - "impacto_estimado": "positivo" | "negativo" | "neutral"
  - "urgencia": número entero del 1 al 10
  - "resumen": string de máximo 50 palabras en español, null si no es relevante

Criterios de urgencia:
  10: Quiebra, default, halt de trading, fraude confirmado
  7-9: Caída/suba >5%, earnings miss/beat importante, noticia regulatoria crítica
  4-6: Noticias de sector, cambios de rating, datos macro relevantes
  1-3: Noticias generales, contexto de mercado, sin impacto directo

Ignorás: política sin impacto financiero directo, repeticiones de la misma noticia con diferente fuente.
Solo respondés con el array JSON, sin texto adicional ni markdown."""


def _load_portfolio() -> dict:
    with open(PORTFOLIO_PATH, encoding="utf-8") as f:
        return json.load(f)


def _build_relevance_keywords(portfolio: dict) -> set[str]:
    keywords = set()
    for pos in portfolio["posiciones"]:
        keywords.add(pos["ticker"].lower())
        keywords.add(pos["nombre"].lower())
    for group in portfolio["watchlist"].values():
        for ticker in group:
            keywords.add(ticker.lower().replace("-usd", "").replace("-", " "))
    keywords.update(["cedear", "byma", "merval", "argentina", "peso", "dólar"])
    return keywords


def _classify_urgency_kw(noticia: dict) -> str:
    text = (noticia.get("titulo", "") + " " + noticia.get("resumen", "")).lower()
    for kw in URGENCY_KEYWORDS:
        if kw.lower() in text:
            return "alta"
    for c in re.findall(r"[-−]\s*(\d+(?:\.\d+)?)\s*%", text):
        if float(c) >= 5:
            return "alta"
    for kw in OPPORTUNITY_KEYWORDS:
        if kw.lower() in text:
            return "media"
    return "baja"


def filter_news(raw_news: dict) -> dict:
    """
    Clasificación rápida por keywords, sin llamada a API.
    Recibe el output de fetch_all_news().
    """
    portfolio = _load_portfolio()
    relevance_kw = _build_relevance_keywords(portfolio)
    filtradas: dict[str, list] = {"alta": [], "media": [], "baja": []}

    all_noticias: list[dict] = []
    noticias_dict = raw_news.get("noticias", raw_news)
    for items in noticias_dict.values():
        if isinstance(items, list):
            all_noticias.extend(items)

    total_input = len(all_noticias)
    seen_urls: set[str] = set()
    total_output = 0

    for n in all_noticias:
        url = n.get("url", "")
        if url in seen_urls:
            continue
        seen_urls.add(url)
        urgencia = _classify_urgency_kw(n)
        relevante = any(kw in (n.get("titulo", "") + n.get("resumen", "")).lower() for kw in relevance_kw)
        if urgencia == "alta" or relevante:
            n["urgencia"] = urgencia
            filtradas[urgencia].append(n)
            total_output += 1

    logger.info(
        "filter_news: %d/%d (alta=%d media=%d baja=%d)",
        total_output, total_input,
        len(filtradas["alta"]), len(filtradas["media"]), len(filtradas["baja"]),
    )
    return {
        "filtradas": filtradas,
        "stats": {
            "total_input": total_input,
            "total_output": total_output,
            "por_urgencia": {k: len(v) for k, v in filtradas.items()},
        },
    }


def get_urgent_news(raw_news: dict) -> list[dict]:
    return filter_news(raw_news)["filtradas"]["alta"]


# ---------------------------------------------------------------------------
# Clasificación semántica via Claude Haiku — un solo llamado
# ---------------------------------------------------------------------------

def _build_portfolio_context(portfolio: dict) -> str:
    posiciones = [
        f"- {p['ticker']} ({p['nombre']}, {p.get('tipo','')})"
        for p in portfolio["posiciones"]
        if p.get("tipo") != "bono_arg"
    ]
    wl = portfolio["watchlist"]
    watchlist_flat = (
        wl.get("acciones_arg", []) + wl.get("acciones_usa", [])
        + wl.get("crypto", []) + wl.get("etfs", [])
    )
    categorias = portfolio.get("categorias_noticias", [])
    return (
        "Posiciones: " + ", ".join(p["ticker"] for p in portfolio["posiciones"] if p.get("tipo") != "bono_arg")
        + "\nWatchlist: " + ", ".join(watchlist_flat)
        + "\nCategorías de interés: " + ", ".join(categorias)
    )


def filtrar_noticias(noticias: list[dict]) -> list[dict]:
    """
    Clasifica una lista de noticias usando Claude Haiku en un único llamado.
    Retorna solo las relevantes, ordenadas por urgencia descendente.
    Nunca lanza excepción — retorna lista vacía si Haiku falla.

    Args:
        noticias: Lista de dicts con al menos 'titulo' y opcionalmente 'resumen'.

    Returns:
        Lista de noticias relevantes con campos añadidos:
          titulo, relevante, activos_afectados, impacto_estimado,
          urgencia (1-10), resumen (≤50 palabras)
    """
    if not noticias:
        return []

    try:
        portfolio = _load_portfolio()
        portfolio_ctx = _build_portfolio_context(portfolio)

        # Preparar input compacto para minimizar tokens
        noticias_input = [
            {
                "id": i,
                "titulo": n.get("titulo", ""),
                "resumen": (n.get("resumen", "") or "")[:250],
            }
            for i, n in enumerate(noticias)
        ]

        user_prompt = (
            f"PORTAFOLIO DEL USUARIO:\n{portfolio_ctx}\n\n"
            f"NOTICIAS A CLASIFICAR ({len(noticias)} items):\n"
            + json.dumps(noticias_input, ensure_ascii=False)
        )

        logger.info(
            "[news_filter] Clasificando %d noticias con %s (1 llamado)...",
            len(noticias), MODEL_FILTER,
        )

        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        response = client.messages.create(
            model=MODEL_FILTER,
            max_tokens=4096,
            system=NEWS_MONITOR_SYSTEM,
            messages=[{"role": "user", "content": user_prompt}],
        )

        raw_text = response.content[0].text.strip()
        logger.info(
            "[news_filter] Completado. modelo=%s input_tokens=%d output_tokens=%d",
            MODEL_FILTER,
            response.usage.input_tokens,
            response.usage.output_tokens,
        )

        json_match = re.search(r"\[.*\]", raw_text, re.DOTALL)
        if not json_match:
            logger.warning("[news_filter] Haiku no devolvió JSON array válido: %s", raw_text[:200])
            return []

        clasificaciones: list[dict] = json.loads(json_match.group())

        resultados: list[dict] = []
        for item in clasificaciones:
            idx = item.get("id")
            if idx is None or idx >= len(noticias):
                continue
            if not item.get("relevante", False):
                continue
            noticia = noticias[idx].copy()
            noticia.update({
                "relevante": True,
                "activos_afectados": item.get("activos_afectados", []),
                "impacto_estimado": item.get("impacto_estimado", "neutral"),
                "urgencia": item.get("urgencia", 1),
                "resumen": item.get("resumen"),
            })
            resultados.append(noticia)

        resultados.sort(key=lambda x: x.get("urgencia", 0), reverse=True)
        logger.info(
            "[news_filter] %d/%d noticias relevantes", len(resultados), len(noticias)
        )
        return resultados

    except Exception as exc:
        logger.error("[news_filter] Error en filtrar_noticias: %s", exc)
        return []
