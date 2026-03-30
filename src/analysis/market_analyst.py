"""
Market analyst — Claude Sonnet como motor de análisis financiero.
System prompt = agent market-analyst (.claude/agents/market-analyst.md)
"""
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import anthropic
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

TZ = ZoneInfo("America/Argentina/Buenos_Aires")
PORTFOLIO_PATH = Path(__file__).parent.parent / "portfolio.json"
MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 2048

# Tipos de alerta — incluye los del flujo N8N y los técnicos
TIPOS_ALERTA = {
    # Tipos principales del flujo de monitoreo
    "CAIDA_HOY": "Caída significativa en el día (>3%)",
    "SUBA_HOY": "Suba significativa en el día (>3%)",
    "PERDIDA_ACUMULADA": "Pérdida acumulada desde el precio de compra (P&L open negativo)",
    # Tipos técnicos adicionales
    "caida_brusca": "Caída brusca de precio (>5%)",
    "ruptura_soporte": "Ruptura de soporte técnico clave",
    "ruptura_resistencia": "Ruptura de resistencia técnica clave",
    "señal_tecnica": "Señal técnica detectada",
    "noticia_urgente": "Noticia urgente con impacto en el activo",
    "sobrecompra": "Activo en zona de sobrecompra (RSI >70)",
    "sobreventa": "Activo en zona de sobreventa (RSI <30)",
    "volumen_anomalo": "Volumen anómalo detectado",
}

# System prompt del agent market-analyst
MARKET_ANALYST_SYSTEM = """Sos un analista financiero especializado en mercados emergentes (Argentina) \
y mercados internacionales (USA, crypto).

Cuando analizás, siempre:
1. Leés el portafolio provisto y evaluás el contexto de la posición (cantidad, PPC, P&L)
2. Evaluás el contexto macroeconómico argentino (tipo de cambio CCL, inflación)
3. Identificás si la oportunidad es para posición larga, corta, o esperar
4. Cuantificás el riesgo/beneficio potencial con horizonte temporal
5. Generás el mensaje WhatsApp en formato conciso y accionable

Tu output SIEMPRE es un JSON válido con exactamente estas claves:
{
  "mensaje_whatsapp": "<texto listo para enviar por WhatsApp, con \\n para saltos de línea>",
  "urgencia": "<ALTA|MEDIA|BAJA>",
  "recomendacion": "<COMPRAR|VENDER|MANTENER|ESPERAR>",
  "horizonte": "<intradía|swing (2-5 días)|posicional (semanas)>"
}

El mensaje_whatsapp debe seguir EXACTAMENTE este formato:
- Urgencia: [ALTA/MEDIA/BAJA]
- Activo: [ticker]
- Situación: [una línea con los números concretos]
- Recomendación: [acción concreta con precio sugerido]
- Motivo: [2-3 líneas de fundamento técnico/fundamental]
- Horizonte: [timeframe]
- Stop-loss: $[precio] ([X]% de riesgo)
- Operación máx: [monto en ARS] (10% del portafolio)

Nunca recomendés más del 10% del portafolio en una sola operación.
Solo respondés con el JSON, sin texto adicional ni markdown."""


def _load_portfolio() -> dict:
    with open(PORTFOLIO_PATH, encoding="utf-8") as f:
        return json.load(f)


def _get_posicion(portfolio: dict, ticker: str) -> dict | None:
    ticker_upper = ticker.upper()
    for pos in portfolio["posiciones"]:
        if pos["ticker"].upper() == ticker_upper:
            return pos
    return None


def _get_watchlist_categoria(portfolio: dict, ticker: str) -> str | None:
    ticker_upper = ticker.upper()
    for cat, tickers in portfolio["watchlist"].items():
        if ticker_upper in [t.upper() for t in tickers]:
            return cat
    return None


def _build_user_prompt(
    ticker: str,
    tipo_alerta: str,
    mensaje_base: str,
    urgencia: str,
    posicion: dict | None,
    watchlist_cat: str | None,
    valor_total_ars: float,
) -> str:
    max_op = valor_total_ars * 0.10
    tipo_desc = TIPOS_ALERTA.get(tipo_alerta, tipo_alerta)

    # Bloque de posición
    if posicion:
        pnl_pct = posicion.get("pnl_open_pct")
        pnl_ars = posicion.get("pnl_open_ars")
        pnl_str = (
            f"{pnl_pct:+.2f}% ({pnl_ars:+,.0f} ARS)"
            if pnl_pct is not None else "N/A"
        )
        peso = posicion["valor_ars"] / valor_total_ars * 100
        tipo = posicion.get("tipo", "")
        mercado = posicion.get("mercado", "")

        posicion_bloque = f"""POSICIÓN EN PORTAFOLIO:
  Ticker:      {posicion['ticker']} — {posicion['nombre']}
  Tipo/Mercado: {tipo} / {mercado}
  Unidades:    {posicion['unidades']}
  PPC:         ${posicion['ppc']:,.2f} ARS
  Precio actual: ${posicion['precio_actual']:,.2f} ARS
  Valor total: ${posicion['valor_ars']:,.0f} ARS
  P&L abierto: {pnl_str}
  Peso portafolio: {peso:.1f}%"""

        if tipo == "cedear":
            posicion_bloque += """

  ⚠️ CEDEAR: Ajustar por ratio CCL. Volumen BYMA bajo → señales de volumen menos confiables.
  Horario BYMA: 11:00–17:00 ARS. Gaps frecuentes por overnight del subyacente USA."""
        elif tipo == "bono_arg":
            posicion_bloque += "\n  ⚠️ BONO ARG: Priorizar fundamental. Soportes en paridad (% del nominal)."

    elif watchlist_cat:
        posicion_bloque = f"WATCHLIST ({watchlist_cat.upper()}): {ticker} es oportunidad potencial, no está en portafolio."
    else:
        posicion_bloque = f"ACTIVO EXTERNO: {ticker} no está en el portafolio ni watchlist."

    if watchlist_cat == "crypto" and not posicion:
        posicion_bloque += "\n  ⚠️ CRYPTO: Mercado 24/7. Usar velas 4h/diarias. Confirmar con cierre de vela."

    return f"""ALERTA DETECTADA:
  Ticker:    {ticker.upper()}
  Tipo:      {tipo_desc} ({tipo_alerta})
  Urgencia:  {urgencia.upper()}
  Detalle:   {mensaje_base}

{posicion_bloque}

CONTEXTO PORTAFOLIO:
  Valor total: ${valor_total_ars:,.0f} ARS
  Operación máx (10%): ${max_op:,.0f} ARS

Analizá esta alerta y devolvé el JSON con mensaje_whatsapp, urgencia, recomendacion y horizonte."""


def analizar_alerta(
    ticker: str,
    tipo_alerta: str,
    mensaje_base: str,
    urgencia: str,
) -> dict:
    """
    Genera análisis técnico y mensaje WhatsApp para una alerta.
    Nunca lanza excepción — retorna fallback con urgencia BAJA si Claude falla.

    Args:
        ticker:       Ticker del activo (ej: "MELI", "BTC-USD")
        tipo_alerta:  "CAIDA_HOY" | "SUBA_HOY" | "PERDIDA_ACUMULADA" | otros
        mensaje_base: Descripción del evento con números concretos
        urgencia:     "ALTA" | "MEDIA" | "BAJA" (o minúsculas)

    Returns:
        {
            "mensaje_whatsapp": str,
            "urgencia": str,        # ALTA / MEDIA / BAJA
            "ticker": str,
            "recomendacion": str,   # COMPRAR / VENDER / MANTENER / ESPERAR
            "horizonte": str,
            "timestamp": str,
        }
    """
    urgencia_norm = urgencia.upper()

    try:
        portfolio = _load_portfolio()
        posicion = _get_posicion(portfolio, ticker)
        watchlist_cat = _get_watchlist_categoria(portfolio, ticker)
        valor_total = portfolio["metadata"]["valor_total_ars"]

        user_prompt = _build_user_prompt(
            ticker=ticker,
            tipo_alerta=tipo_alerta,
            mensaje_base=mensaje_base,
            urgencia=urgencia_norm,
            posicion=posicion,
            watchlist_cat=watchlist_cat,
            valor_total_ars=valor_total,
        )

        logger.info(
            "[market_analyst] Analizando %s / %s con %s...",
            ticker.upper(), tipo_alerta, MODEL,
        )

        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=MARKET_ANALYST_SYSTEM,
            messages=[{"role": "user", "content": user_prompt}],
        )

        raw_text = response.content[0].text.strip()
        logger.info(
            "[market_analyst] Completado. modelo=%s input_tokens=%d output_tokens=%d",
            MODEL,
            response.usage.input_tokens,
            response.usage.output_tokens,
        )

        json_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
        if not json_match:
            raise ValueError(f"Respuesta sin JSON válido: {raw_text[:200]}")

        parsed = json.loads(json_match.group())

        return {
            "ticker": ticker.upper(),
            "mensaje_whatsapp": parsed.get("mensaje_whatsapp", raw_text),
            "urgencia": parsed.get("urgencia", urgencia_norm),
            "recomendacion": parsed.get("recomendacion", "MANTENER"),
            "horizonte": parsed.get("horizonte", "swing (2-5 días)"),
            "timestamp": datetime.now(tz=TZ).isoformat(),
        }

    except Exception as exc:
        logger.error("[market_analyst] Error analizando %s: %s", ticker, exc)
        return {
            "ticker": ticker.upper(),
            "mensaje_whatsapp": (
                f"⚠️ Alerta {ticker.upper()} — {tipo_alerta}\n"
                f"{mensaje_base}\n\n"
                f"(Análisis automático no disponible temporalmente)"
            ),
            "urgencia": "BAJA",
            "recomendacion": "ESPERAR",
            "horizonte": "swing (2-5 días)",
            "timestamp": datetime.now(tz=TZ).isoformat(),
            "error": str(exc),
        }


# ---------------------------------------------------------------------------
# Análisis completo de portafolio
# ---------------------------------------------------------------------------

MARKET_ANALYST_FULL_SYSTEM = """Sos un analista financiero especializado en mercados emergentes (Argentina) \
y mercados internacionales (USA, crypto).

Cuando analizás el portafolio completo:
1. Evaluás cada posición individualmente (P&L, contexto técnico)
2. Considerás el contexto macroeconómico argentino
3. Identificás oportunidades en la watchlist
4. Generás recomendaciones concretas respetando el límite del 10% por operación
5. Priorizás alertas urgentes (caídas >5%)

Respondés siempre en español, de forma concisa y accionable."""


def _build_analysis_prompt(
    portfolio: dict,
    precios: dict,
    noticias_filtradas: dict,
    dry_run: bool = False,
) -> str:
    valor_total = portfolio["metadata"]["valor_total_ars"]
    max_operacion = valor_total * 0.10
    posiciones_str = json.dumps(portfolio["posiciones"], ensure_ascii=False, indent=2)
    precios_str = json.dumps(precios, ensure_ascii=False, indent=2)
    noticias_str = json.dumps(
        {
            "urgentes": noticias_filtradas.get("alta", [])[:5],
            "importantes": noticias_filtradas.get("media", [])[:5],
        },
        ensure_ascii=False,
        indent=2,
    )

    return f"""PORTAFOLIO ACTUAL
Valor total: ${valor_total:,.0f} ARS | Operación máx: ${max_operacion:,.0f} ARS
Posiciones:
{posiciones_str}

PRECIOS ACTUALES (yfinance):
{precios_str}

NOTICIAS RELEVANTES:
{noticias_str}

Generá un reporte con estas secciones:
### RESUMEN EJECUTIVO
### ALERTAS URGENTES
### ANÁLISIS POR POSICIÓN
### RECOMENDACIONES
### OPORTUNIDADES EN WATCHLIST
### PRÓXIMOS EVENTOS A MONITOREAR

{"[MODO DRY RUN]" if dry_run else ""}"""


def analyze(
    precios: dict,
    noticias_filtradas: dict,
    dry_run: bool = False,
) -> dict:
    """Análisis completo del portafolio con Claude."""
    portfolio = _load_portfolio()
    user_prompt = _build_analysis_prompt(portfolio, precios, noticias_filtradas, dry_run)

    logger.info("[market_analyst] Iniciando análisis completo con %s...", MODEL)
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=MARKET_ANALYST_FULL_SYSTEM,
        messages=[{"role": "user", "content": user_prompt}],
    )
    analysis_text = response.content[0].text
    logger.info(
        "[market_analyst] Análisis completo. modelo=%s input_tokens=%d output_tokens=%d",
        MODEL,
        response.usage.input_tokens,
        response.usage.output_tokens,
    )

    tiene_alertas = "ALERTA" in analysis_text.upper() or "URGENTE" in analysis_text.upper()

    return {
        "analisis": analysis_text,
        "tiene_alertas_urgentes": tiene_alertas,
        "modelo": MODEL,
        "tokens_usados": {
            "input": response.usage.input_tokens,
            "output": response.usage.output_tokens,
        },
        "timestamp": datetime.now(tz=TZ).isoformat(),
        "dry_run": dry_run,
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--test-alerta", action="store_true")
    args = parser.parse_args()

    if args.test_alerta:
        result = analizar_alerta(
            ticker="MELI",
            tipo_alerta="CAIDA_HOY",
            mensaje_base="MELI bajó -6.2% hoy. Precio actual $19.890 ARS vs PPC $21.676 ARS. P&L open -8.24%.",
            urgencia="ALTA",
        )
        print("\n" + "=" * 60)
        print(result["mensaje_whatsapp"])
        print("=" * 60)
        print(f"Recomendación: {result['recomendacion']} | Horizonte: {result['horizonte']}")
    else:
        precios_mock = {
            "MELI": {"precio": 19890.0, "variacion_pct": -6.2},
            "NU": {"precio": 10020.0, "variacion_pct": -1.0},
            "XLE": {"precio": 46.04, "variacion_pct": 0.5},
        }
        result = analyze(precios_mock, {"alta": [], "media": []}, dry_run=args.dry_run)
        print("\n" + "=" * 60)
        print(result["analisis"])
        print("=" * 60)
