---
name: analisis-tecnico
description: >
  Aplicar análisis técnico a activos financieros: acciones ARG (CEDEARs), acciones USA,
  crypto y bonos. Usar este skill siempre que se necesite interpretar gráficos de precios,
  calcular indicadores técnicos (RSI, MACD, medias móviles, Bollinger Bands, volumen),
  detectar patrones de velas japonesas, identificar soportes/resistencias, o evaluar
  señales de entrada y salida para una posición. Activar también cuando el usuario
  mencione términos como "tendencia", "soporte", "resistencia", "overbought", "cruce de
  medias", "divergencia", "breakout", "pull-back" o pide saber si "es buen momento para
  entrar/salir".
---

# Análisis Técnico para Portfolio Agent

## Principio fundamental

El análisis técnico evalúa probabilidades, no certezas. Toda señal debe expresarse con
un horizonte temporal, un nivel de invalidación (stop-loss) y una relación riesgo/beneficio.
Nunca emitas una recomendación técnica sin estos tres elementos.

---

## Indicadores disponibles y cuándo usarlos

### Tendencia
| Indicador | Cuándo usarlo | Señal clave |
|-----------|--------------|-------------|
| Media móvil simple (SMA 20/50/200) | Dirección de tendencia general | Precio sobre SMA200 = tendencia alcista |
| Media móvil exponencial (EMA 9/21) | Tendencias de corto plazo, más reactiva | Cruce EMA9 sobre EMA21 = impulso alcista |
| MACD (12/26/9) | Cambios de momentum y cruces | Cruce de línea MACD sobre señal = compra |

### Momentum
| Indicador | Cuándo usarlo | Señal clave |
|-----------|--------------|-------------|
| RSI (14 períodos) | Detectar sobrecompra/sobreventa | >70 overbought, <30 oversold |
| Stochastico (14,3,3) | Reversiones en rango lateral | Cruce en zona <20 = posible rebote |

### Volatilidad
| Indicador | Cuándo usarlo | Señal clave |
|-----------|--------------|-------------|
| Bollinger Bands (20, 2σ) | Expansión/contracción de volatilidad | Precio toca banda inferior = posible rebote |
| ATR (14) | Calcular stop-loss dinámico | Stop = entrada − (1.5 × ATR) |

### Volumen
- Volumen alto en ruptura de resistencia = confirmación de breakout
- Volumen decreciente en tendencia = posible agotamiento
- Volumen alto en vela de reversión = señal fuerte

---

## Patrones de velas japonesas prioritarios

### Reversión alcista (buscar en soporte o tras caída)
- **Martillo (Hammer)**: mecha inferior larga, cuerpo pequeño arriba
- **Envolvente alcista (Bullish Engulfing)**: vela verde engloba la roja anterior
- **Morning Star**: 3 velas, gap a la baja + indecisión + gap al alza
- **Doji de pie largo**: en soporte señala indecisión → posible reversión

### Reversión bajista (buscar en resistencia o tras subida)
- **Estrella fugaz (Shooting Star)**: mecha superior larga, cuerpo pequeño abajo
- **Envolvente bajista (Bearish Engulfing)**: vela roja engloba la verde anterior
- **Evening Star**: inverso del Morning Star

### Continuación de tendencia
- **Tres soldados blancos**: 3 velas verdes sucesivas de cuerpo largo = fuerza alcista
- **Bandera (Flag)**: consolidación lateral breve en tendencia = continúa tras ruptura

---

## Soportes y resistencias

### Cómo identificarlos
1. **Máximos y mínimos anteriores**: niveles donde el precio rebotó al menos 2 veces
2. **Números redondos**: $100, $50, $1000 actúan como soporte/resistencia psicológica
3. **SMA 50 y SMA 200**: funcionan como soporte/resistencia dinámico
4. **Fibonacci retracements** (38.2%, 50%, 61.8%): tras movimiento fuerte, evaluar pullback

### Regla de inversión de roles
Un soporte roto se convierte en resistencia. Una resistencia superada se convierte en soporte.
Confirmar siempre con volumen.

---

## Flujo de análisis — seguir este orden

```
1. TENDENCIA MAYOR (vela semanal o diaria)
   → ¿Alcista, bajista o lateral?
   → SMA 200: ¿precio arriba o abajo?

2. CONTEXTO DE MEDIANO PLAZO (vela diaria o 4h)
   → MACD: ¿momentum positivo o negativo?
   → ¿Cerca de soporte o resistencia clave?

3. SEÑAL DE ENTRADA (vela 1h o 4h)
   → RSI: ¿en zona extrema?
   → ¿Patrón de vela de reversión o continuación?
   → ¿Volumen confirma?

4. GESTIÓN DE RIESGO
   → Stop-loss: nivel de invalidación técnica (bajo el soporte o 1.5×ATR)
   → Take-profit: próxima resistencia o relación 1:2 riesgo/beneficio mínima
   → Tamaño de posición: nunca superar el 10% del portafolio (regla de negocio)
```

---

## Formato de salida para señales técnicas

Siempre estructurar las señales así para el mensaje WhatsApp:

```
📊 ANÁLISIS TÉCNICO — [TICKER]
Temporalidad: [diario/4h/1h]

Tendencia: [ALCISTA / BAJISTA / LATERAL]
Señal: [descripción concisa de qué se observa]

Entrada sugerida: $[precio]
Stop-loss:        $[precio] ([%] de riesgo)
Target 1:         $[precio] (ratio 1:[X])
Target 2:         $[precio] (ratio 1:[X])

Indicadores:
  RSI(14): [valor] → [interpretación]
  MACD:    [cruce / divergencia / sin señal]
  Volumen: [confirma / no confirma]

Invalidación: Si cierra [por debajo/encima] de $[nivel], la tesis queda anulada.
```

---

## Consideraciones especiales por tipo de activo

### CEDEARs argentinos
- Considerar ajuste por ratio de conversión y tipo de cambio CCL
- Alta correlación con el activo subyacente USA, pero puede haber desvíos por liquidez local
- Volumen en BYMA suele ser bajo → señales de volumen menos confiables que en NYSE/NASDAQ
- Horario: 11:00–17:00 ARS. Gaps frecuentes por movimiento overnight del activo USA

### Acciones USA (NYSE / NASDAQ)
- Pre-market y after-hours pueden generar gaps importantes
- Earnings dates: evitar señales técnicas los 3 días previos a resultados
- El volumen promedio de 20 ruedas es la referencia para validar breakouts

### Crypto (BTC, ETH, altcoins)
- Mercado 24/7 → usar velas de 4h o diarias para filtrar ruido
- BTC domina la correlación: si BTC cae fuerte, señales alcistas en altcoins pierden validez
- Soporte clave en BTC actúa como soporte implícito para el resto del mercado crypto
- Volumen en exchanges spot (Binance, Coinbase) es la referencia

### Bonos soberanos argentinos
- Análisis técnico aplicable pero con ruido político muy alto
- Priorizar análisis fundamental sobre técnico en bonos ARG
- Soportes/resistencias en paridad (% del valor nominal) son los niveles clave

---

## Gotchas — errores frecuentes a evitar

- **No usar RSI aislado**: un RSI en 75 en tendencia alcista fuerte puede seguir subiendo semanas. Siempre combinar con al menos otro indicador.
- **No confundir pullback con reversión**: un retroceso a la SMA20 en tendencia alcista es oportunidad de compra, no señal de venta.
- **Divergencias falsas en crypto**: el mercado 24/7 genera divergencias en RSI/MACD que no se confirman. Exigir confirmación en vela de cierre.
- **Volumen bajo en BYMA**: con menos de 3 ruedas de confirmación de volumen, no emitir señal técnica basada en volumen para CEDEARs.
- **Nunca recomendar entrada sin stop-loss definido**: es obligatorio incluirlo en toda señal generada.