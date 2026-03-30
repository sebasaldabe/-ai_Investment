"""
FastAPI — API principal del Investment Agent.

Endpoints:
  GET  /health
  GET  /precios/portfolio
  GET  /precios/{ticker}
  GET  /noticias
  GET  /noticias/{ticker}
  POST /analizar
  POST /filtrar-noticias
"""
import logging
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

load_dotenv()

# Configurar logging antes de importar módulos propios
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

TZ = ZoneInfo("America/Argentina/Buenos_Aires")

# Imports de módulos propios (relativos al proyecto)
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.fetchers.price_fetcher import fetch_portfolio_prices, fetch_price
from src.fetchers.news_fetcher import (
    fetch_all_news,
    fetch_news_by_ticker,
    NEWS_FEEDS,
    TICKER_FEEDS,
)
from src.analysis.market_analyst import analizar_alerta, TIPOS_ALERTA
from src.analysis.news_filter import filtrar_noticias
from src.notifications.whatsapp import enviar_alerta


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------

class AnalizarAlertaRequest(BaseModel):
    ticker: str = Field(..., description="Ticker del activo. Ej: MELI, BTC-USD, NVDA")
    tipo_alerta: str = Field(
        ...,
        description=(
            "Tipo de alerta. Principales: CAIDA_HOY, SUBA_HOY, PERDIDA_ACUMULADA. "
            "Técnicos: caida_brusca, ruptura_soporte, ruptura_resistencia, "
            "señal_tecnica, noticia_urgente, sobrecompra, sobreventa, volumen_anomalo"
        ),
    )
    mensaje_base: str = Field(..., description="Descripción del evento con números concretos")
    urgencia: str = Field(
        "MEDIA",
        description="Nivel de urgencia: ALTA, MEDIA o BAJA",
    )


class FiltrarNoticiasRequest(BaseModel):
    noticias: list[dict[str, Any]] = Field(
        ...,
        description="Lista de noticias. Cada item debe tener 'titulo' y opcionalmente 'resumen'.",
        min_length=1,
    )


class NotificarRequest(BaseModel):
    mensaje: str = Field(..., description="Texto del mensaje a enviar por WhatsApp")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Investment Agent API iniciando — %s", datetime.now(tz=TZ).isoformat())
    yield
    logger.info("Investment Agent API detenida")


app = FastAPI(
    title="AI Investment Agent",
    description="Monitoreo de portafolio argentino con análisis via Claude",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health():
    """Verifica que la API está funcionando."""
    return {
        "status": "ok",
        "timestamp": datetime.now(tz=TZ).isoformat(),
        "timezone": "America/Argentina/Buenos_Aires",
        "version": "1.0.0",
    }


@app.get("/precios/portfolio")
async def precios_portfolio():
    """
    Obtiene precios actuales de todas las posiciones del portafolio.
    Los bonos ARG se incluyen en la respuesta pero marcados como skipped.
    """
    logger.info("GET /precios/portfolio")
    try:
        result = fetch_portfolio_prices()
        return JSONResponse(content=result)
    except Exception as exc:
        logger.error("Error en /precios/portfolio: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/precios/{ticker}")
async def precio_ticker(ticker: str):
    """
    Obtiene el precio actual de un ticker específico.
    Funciona para cualquier ticker válido en yfinance (acciones USA, crypto, ETFs).
    Ejemplos: MELI, NU, XLE, NVDA, BTC-USD, SPY
    """
    ticker_upper = ticker.upper()
    logger.info("GET /precios/%s", ticker_upper)
    result = fetch_price(ticker_upper)
    if result is None:
        raise HTTPException(
            status_code=404,
            detail=f"No se pudo obtener precio para '{ticker_upper}'. "
                   "Verificá que el ticker sea válido en yfinance.",
        )
    return JSONResponse(content=result)


@app.get("/noticias")
async def noticias_todas(categoria: str | None = None):
    """
    Obtiene noticias de todas las categorías (o una específica via ?categoria=X).
    Categorías disponibles: mercado_arg, mercado_usa, tecnologia_ai,
    energia, finanzas, crypto, cedears
    """
    if categoria:
        logger.info("GET /noticias?categoria=%s", categoria)
        from src.fetchers.news_fetcher import fetch_news_by_categoria
        result = fetch_news_by_categoria(categoria)
    else:
        logger.info("GET /noticias (todas las categorías)")
        result = fetch_all_news()

    return JSONResponse(content=result)


@app.get("/noticias/{ticker}")
async def noticias_ticker(ticker: str):
    """
    Obtiene noticias específicas para un ticker del portafolio o watchlist.
    Tickers con feed configurado: MELI, NU, XLE, NVDA, TSLA, BTC-USD
    """
    ticker_upper = ticker.upper()
    logger.info("GET /noticias/%s", ticker_upper)
    result = fetch_news_by_ticker(ticker_upper)
    return JSONResponse(content=result)


@app.post("/analizar")
async def analizar(body: AnalizarAlertaRequest):
    """
    Genera un análisis técnico y mensaje WhatsApp para una alerta de un activo.

    Usa Claude Sonnet para analizar el contexto del portafolio + la alerta
    y devolver una recomendación estructurada con formato listo para enviar.

    Tipos de alerta válidos: caida_brusca, ruptura_soporte, ruptura_resistencia,
    señal_tecnica, noticia_urgente, sobrecompra, sobreventa, volumen_anomalo
    """
    logger.info(
        "POST /analizar — ticker=%s tipo=%s urgencia=%s",
        body.ticker, body.tipo_alerta, body.urgencia,
    )

    if body.tipo_alerta not in TIPOS_ALERTA:
        raise HTTPException(
            status_code=422,
            detail={
                "error": f"tipo_alerta '{body.tipo_alerta}' no reconocido",
                "tipos_validos": list(TIPOS_ALERTA.keys()),
            },
        )

    try:
        result = analizar_alerta(
            ticker=body.ticker,
            tipo_alerta=body.tipo_alerta,
            mensaje_base=body.mensaje_base,
            urgencia=body.urgencia,
        )
        return JSONResponse(content=result)
    except ValueError as exc:
        logger.error("Error de parseo en /analizar: %s", exc)
        raise HTTPException(status_code=502, detail=f"Error procesando respuesta de Claude: {exc}")
    except Exception as exc:
        logger.error("Error en /analizar: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/filtrar-noticias")
async def filtrar_noticias_endpoint(body: FiltrarNoticiasRequest):
    """
    Clasifica una lista de noticias usando Claude Haiku (un solo llamado).
    System prompt = agent news-monitor.

    Devuelve solo las relevantes para el portafolio, enriquecidas con:
    - activos_afectados (list[str])
    - impacto_estimado: "positivo" | "negativo" | "neutral"
    - urgencia (int, 1-10)
    - resumen (str, máx 50 palabras)

    Ordenadas por urgencia descendente.
    """
    logger.info("POST /filtrar-noticias — %d noticias recibidas", len(body.noticias))
    relevantes = filtrar_noticias(body.noticias)
    return JSONResponse(content={
        "relevantes": relevantes,
        "total_input": len(body.noticias),
        "total_relevantes": len(relevantes),
    })


@app.post("/notificar")
async def notificar(body: NotificarRequest):
    """
    Envía un mensaje por WhatsApp via Twilio.
    Nunca retorna error HTTP — siempre devuelve { success, message_sid, error }.
    Si Twilio no está configurado, success=False con el error descriptivo.
    """
    logger.info("POST /notificar — %d chars", len(body.mensaje))
    result = enviar_alerta(body.mensaje)
    return JSONResponse(content=result)


@app.get("/")
async def root():
    return {
        "mensaje": "AI Investment Agent API",
        "endpoints": {
            "health": "GET /health",
            "precios_portfolio": "GET /precios/portfolio",
            "precio_ticker": "GET /precios/{ticker}",
            "noticias": "GET /noticias",
            "noticias_por_categoria": "GET /noticias?categoria={categoria}",
            "noticias_ticker": "GET /noticias/{ticker}",
            "analizar_alerta": "POST /analizar",
            "filtrar_noticias": "POST /filtrar-noticias",
            "notificar_whatsapp": "POST /notificar",
        },
        "categorias_noticias": list(NEWS_FEEDS.keys()),
        "tickers_con_feed": list(TICKER_FEEDS.keys()),
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("API_HOST", "0.0.0.0")
    port = int(os.environ.get("API_PORT", "8000"))
    uvicorn.run("src.api.main:app", host=host, port=port, reload=True)
