"""
Test end-to-end del flujo completo del Investment Agent.
Llama directamente a las funciones Python (no requiere servidor corriendo).

Uso: python src/test_flujo.py
"""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# Asegurar que el root del proyecto está en el path
sys.path.insert(0, str(Path(__file__).parent.parent))

from dotenv import load_dotenv
load_dotenv()

TZ = ZoneInfo("America/Argentina/Buenos_Aires")


def separador(titulo: str) -> None:
    ancho = 60
    print("\n" + "=" * ancho)
    print(f"  {titulo}")
    print("=" * ancho)


def paso(n: int, desc: str) -> None:
    print(f"\n[PASO {n}] {desc}")
    print("-" * 50)


# ---------------------------------------------------------------------------
# PASO 1 — Obtener precios del portafolio
# ---------------------------------------------------------------------------
separador("AI INVESTMENT AGENT — TEST FLUJO COMPLETO")
print(f"Timestamp: {datetime.now(tz=TZ).strftime('%d/%m/%Y %H:%M:%S %Z')}")

paso(1, "Obtener precios del portafolio (yfinance)")

from src.fetchers.price_fetcher import fetch_portfolio_prices

precios_result = fetch_portfolio_prices()
precios = precios_result.get("precios", {})
skipped = precios_result.get("skipped", [])

print(f"Skipped (bonos ARG): {skipped}")
for ticker, data in precios.items():
    if "error" in data:
        print(f"  ❌ {ticker}: {data['error']}")
    else:
        var = data.get("variacion_pct")
        var_str = f"{var:+.2f}%" if var is not None else "N/A"
        print(f"  ✓ {ticker}: ${data['precio']:,.4f} ({var_str})")

# ---------------------------------------------------------------------------
# PASO 2 — Simular alerta CAIDA_HOY para MELI
# ---------------------------------------------------------------------------
paso(2, "Simular alerta CAIDA_HOY para MELI")

# Usar precio real si lo obtuvimos, sino usar el del portfolio.json
meli_precio = precios.get("MELI", {}).get("precio")
meli_var = precios.get("MELI", {}).get("variacion_pct")

if meli_precio and meli_var is not None:
    mensaje_alerta = (
        f"MELI bajó {meli_var:+.2f}% hoy. "
        f"Precio actual ${meli_precio:,.2f} USD vs PPC $21.676 ARS. "
        f"P&L open -8.24% (-$116.120 ARS)."
    )
    urgencia_alerta = "ALTA" if meli_var <= -3 else "MEDIA"
else:
    # Fallback con datos del portfolio.json
    mensaje_alerta = (
        "MELI bajó -6.2% hoy (simulado). "
        "Precio actual $19.890 ARS vs PPC $21.676 ARS. "
        "P&L open -8.24% (-$116.120 ARS)."
    )
    urgencia_alerta = "ALTA"

print(f"Alerta generada:")
print(f"  ticker:       MELI")
print(f"  tipo_alerta:  CAIDA_HOY")
print(f"  urgencia:     {urgencia_alerta}")
print(f"  mensaje_base: {mensaje_alerta}")

# ---------------------------------------------------------------------------
# PASO 3 — Llamar a analizar_alerta() (equivalente a POST /analizar)
# ---------------------------------------------------------------------------
paso(3, "Analizar alerta con Claude Sonnet (market-analyst)")

from src.analysis.market_analyst import analizar_alerta

analisis = analizar_alerta(
    ticker="MELI",
    tipo_alerta="CAIDA_HOY",
    mensaje_base=mensaje_alerta,
    urgencia=urgencia_alerta,
)

print("\n📱 MENSAJE WHATSAPP GENERADO:")
print("─" * 50)
print(analisis["mensaje_whatsapp"])
print("─" * 50)
print(f"\nRecomendación: {analisis['recomendacion']}")
print(f"Horizonte:     {analisis['horizonte']}")
print(f"Urgencia:      {analisis['urgencia']}")
if "error" in analisis:
    print(f"⚠️  Análisis via fallback (Claude no disponible): {analisis['error']}")

# ---------------------------------------------------------------------------
# PASO 4 — Obtener noticias categoría mercado_arg
# ---------------------------------------------------------------------------
paso(4, "Obtener noticias (categoría: mercado_arg)")

from src.fetchers.news_fetcher import fetch_news_by_categoria

noticias_result = fetch_news_by_categoria("mercado_arg")
noticias_raw = noticias_result.get("noticias", [])
total_noticias = noticias_result.get("total", 0)

print(f"Noticias obtenidas: {total_noticias}")
if noticias_raw:
    print("Primeras 3 titulares:")
    for n in noticias_raw[:3]:
        print(f"  • {n.get('titulo', 'sin título')[:80]}")

# ---------------------------------------------------------------------------
# PASO 5 — Filtrar noticias con Claude Haiku (equivalente a POST /filtrar-noticias)
# ---------------------------------------------------------------------------
paso(5, "Filtrar noticias con Claude Haiku (news-monitor)")

from src.analysis.news_filter import filtrar_noticias

if noticias_raw:
    relevantes = filtrar_noticias(noticias_raw)

    print(f"\nNoticias relevantes: {len(relevantes)}/{len(noticias_raw)}")
    if relevantes:
        print("\nTop noticias por urgencia:")
        for i, n in enumerate(relevantes[:5], 1):
            activos = ", ".join(n.get("activos_afectados", [])) or "—"
            impacto = n.get("impacto_estimado", "neutral")
            urgencia_n = n.get("urgencia", 0)
            resumen = n.get("resumen", n.get("titulo", ""))[:80]
            print(f"\n  [{i}] Urgencia: {urgencia_n}/10 | Impacto: {impacto} | Activos: {activos}")
            print(f"       {resumen}")
    else:
        print("(No se encontraron noticias relevantes para el portafolio)")
else:
    print("Sin noticias para filtrar (feed vacío o error de conexión)")
    relevantes = []

# ---------------------------------------------------------------------------
# PASO 6 — Mostrar mensaje final sin enviar WhatsApp
# ---------------------------------------------------------------------------
paso(6, "Mensaje final (SIN enviar WhatsApp — modo test)")

print("\n📱 MENSAJE QUE SE ENVIARÍA POR WHATSAPP:")
print("─" * 50)
print(analisis["mensaje_whatsapp"])
if relevantes:
    print(f"\n📰 Adjunto: {len(relevantes)} noticias relevantes filtradas")
    for n in relevantes[:3]:
        print(f"  • [{n.get('urgencia',0)}/10] {n.get('titulo','')[:70]}")
print("─" * 50)
print("\n✅ Para enviar realmente: llamar a enviar_alerta() de src/notifications/whatsapp.py")
print("   o POST /notificar con el mensaje_whatsapp generado")

# ---------------------------------------------------------------------------
# Resumen final
# ---------------------------------------------------------------------------
separador("RESUMEN DEL FLUJO")
print(f"  Precios obtenidos:        {len(precios)} tickers ({len(skipped)} skipped)")
print(f"  Análisis Claude Sonnet:   {'✓ OK' if 'error' not in analisis else '⚠ fallback'}")
print(f"  Noticias obtenidas:       {total_noticias}")
print(f"  Noticias relevantes:      {len(relevantes)}")
print(f"  WhatsApp enviado:         NO (modo test)")
print(f"\n  Timestamp: {datetime.now(tz=TZ).strftime('%d/%m/%Y %H:%M:%S')}")
