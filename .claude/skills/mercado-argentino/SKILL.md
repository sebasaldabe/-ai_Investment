---
name: mercado-argentino
description: Usar cuando se trabaja con activos del mercado argentino: CEDEARs,
             bonos, acciones BYMA, tipo de cambio. Contiene particularidades 
             del mercado local que Claude no conoce por defecto.
---

# Mercado Argentino — contexto especial

## Tickers locales vs USA
Los CEDEARs cotizan en ARS pero replican acciones USA. 
Ticker AAPL en BYMA = AAPL en Nasdaq pero ajustado por ratio de conversión y CCL.

## Fuentes confiables para ARG
- Precios BYMA: https://open.bymadata.com.ar
- Cotizaciones: Rava Bursátil API, InvertirOnline API
- Noticias: Ámbito Financiero, El Cronista, InfoBAE Economía

## Consideraciones especiales
- Siempre incluir el tipo de cambio CCL al analizar CEDEARs
- El horario de mercado ARG es 11:00-17:00 ARS (UTC-3)
- Los bonos soberanos argentinos tienen alta volatilidad política