# Portfolio Investment Agent

## Propósito
Agente autónomo que monitorea mercados argentinos e internacionales 
y envía alertas por WhatsApp al dueño del portafolio.

## Stack técnico
- Python 3.11, APScheduler, requests, BeautifulSoup
- Claude API (claude-sonnet-4-6) como motor de análisis
- Twilio API para WhatsApp
- Fuentes: Yahoo Finance, Ámbito Financiero, BYMA, CoinGecko

## Portafolio del usuario
Ver `src/portfolio.json` — siempre leer antes de generar análisis.
Las posiciones incluyen: acciones ARG (CEDEARs), acciones USA, crypto.

## Reglas de negocio críticas
- Nunca recomendar más del 10% del portafolio en una sola operación
- Alertas urgentes (caída >5%) se envían inmediatamente fuera del ciclo normal
- Siempre incluir el motivo fundamental de la recomendación
- Distinguir entre mercado ARG (horario BYMA) y USA (NYSE/NASDAQ)

## Comandos comunes
- `python src/scheduler.py` — inicia el loop principal
- `python src/data_fetcher.py --test` — prueba las fuentes de datos
- `python src/claude_analyst.py --dry-run` — testea análisis sin enviar WA

## Cómo correr tests
`pytest tests/ -v`