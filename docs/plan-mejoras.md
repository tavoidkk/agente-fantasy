# Plan de mejoras — Fantasy Advisor

Documento de trabajo para implementar por fases. Las reglas técnicas y los comandos están en
`AGENTS.md`; este archivo describe **qué** se cambia, **dónde** y **cómo se valida**.

## Estado de ejecución (19 nov 2026)

Implementación completa de F0–F10 con sesión real de LALIGA. Gate: **52 tests OK**,
`py_compile` y `node --check` limpios. Verificación en navegador sin errores de consola.

Corrección posterior (19 nov 2026): radar sin orden invertido y con grupos B/C visibles
(60 A · 0 B · 28 C con los datos reales), ofertas limitadas a mis 7 anuncios y regla
`precio ofrecido > valor del jugador → vender`, caducidad real desde `expirationDate`,
cards de mercado compactas con CTA, gráfica de una sola línea, banquillo y entrenadores
debajo del campo y scroll spy en el sidebar.

Actualización (13 dic 2026): la sincronización de FutbolFantasy pasa a segundo plano y deja de
bloquear el panel (el rebuild baja de ~60 s a ~12,5 s con la caché FF caducada); el rebuild
publica progreso por fases en `/api/progress` y el frontend lo muestra en un modal bloqueante
(`<dialog>`) con barra animada real solo en la carga inicial y el refresco manual, mientras el
auto-refresco cada 60 s usa `ETag`/`If-None-Match` de forma silenciosa y conserva selección,
formación, filtros y scroll.

| Fase | Estado | Entregado | Pendiente / limitación |
| --- | --- | --- | --- |
| F0 | Hecho | `/api/diagnostics`, tiempos por etapa, `sync_runs`, fix de `bid_guidance` | No se creó el volcado crudo a disco: se validó contra la API en vivo |
| F1 | Parcial | Snapshot SQLite, `ETag`/304, primera pintura ~0,9 s, refresh en background, perfil local | El rebuild completo sigue ~15 s (recorre actividad 0..100); no hay SSE, refresh cada 5 min con ETag; el backfill de actividad no se separó en worker |
| F2 | Hecho | `web/lineup-board.js` (`field`/`bench`/`side`) reutilizado en plantilla y partidos | Alturas con `clamp()`/media query, no `aspect-ratio`; el modal de rival usa tarjetas, no el tablero readonly |
| F3 | Hecho | Campo más grande, XI editable, suplentes y entrenadores abajo, P/L con color | — |
| F4 | Hecho | 32 anuncios visibles (antes se ocultaban 6), caducidad real de `expirationDate` con `hh:mm:ss`, fallback local solo si falta | El contador cae si el anuncio caduca; la API puede dejar de publicar el campo |
| F5 | Hecho | Un solo “PRECIO DE SALIDA”, P/L verde/rojo, card “Vigilar” con importes concretos, gráfica de una sola línea y delta del periodo | Gráfica sin selector 7/30 ni crosshair; máximo/mínimo siguen en cards |
| F6 | Hecho | Radar A–D con orden por calidad de cláusula (recuperación ascendente), cap por grupo para no perder B/C, filtro de estado, contador en vivo y escudo por jugador | Sin escudo de manager (la API no lo expone de forma confirmada) |
| F7 | Hecho | Sección “Ofertas recibidas” solo con mis anuncios (`sellerTeam.id`), precio ofrecido vs valor del jugador y recomendación Vender/No vender | La API no publica el importe de cada oferta: se usa `salePrice` del anuncio, etiquetado |

| F8 | Hecho | Modal con pestañas por posición, filtro propio que preserva la selección, contador 24 h y totales | Sin buscador/orden internos ni tablero readonly dentro del modal |
| F9 | Parcial | `nextFixtures` con `kickoffAt`, `kickoffCountdown` y solo partidos futuros | FF no publica número de jornada; no hay auto-refresh al terminar el último partido |
| F10 | Hecho | 52 tests (nuevos: `formatting`, `radar`, `storage`, `web_helpers`), QA con payload real y navegador | Revisión visual a 360/768/1440 px y `prefers-reduced-motion` no ejecutada |

Decisiones aplicadas: perfil local monousuario en SQLite; IA oculta (los endpoints siguen en 410);
`bid_guidance()` usa solo la prima base observada para el objetivo y añade ajustes para el techo;
ninguna operación de escritura en LALIGA.

## 1. Diagnóstico verificado en el código actual

| Problema reportado | Evidencia en el código | Causa probable |
| --- | --- | --- |
| La IA no sirve | `web.py` devuelve HTTP 410 en `/api/ai-advice` y `/api/ai-test`, aunque `ai.py` y `settings.html` siguen existiendo | Función desactivada a propósito; la UI no lo explica |
| Todo tarda en cargar | `dashboard_data()` llama a LALIGA varias veces, recorre la actividad de la página 0 a la 100 y espera la sincronización de FutbolFantasy antes de devolver nada | Un único snapshot monolítico, sin caché persistente ni respuesta parcial |
| “Bajo 58 M al día” | `web.py:917-927`: a veces suma `dailyChange` de FF y a veces resta el `teamValue` de ayer, que incluye fichajes/ventas | Se mezclan dos métricas distintas y se etiquetan como “cambio de precio” |
| Mercado 24 h raro | `web.py:353-358` oculta filas sin `dailyChange`; el matching usa `nickname` y rechaza nombres ambiguos; no se lee ningún campo de expiración del listing | Nombres sin match y listings sin fecha de fin; se están escondiendo jugadores en vez de explicarlos |
| Dos precios de salida en la ficha | `app.js:224` asigna `purchasePrice = asking` para jugadores del mercado y `app.js:241` vuelve a pintar “PRECIO DE SALIDA” si `asking !== value` | Bloque duplicado por dos caminos de render |
| La card “Vigilar” no se entiende | El radar usa `recommendation` y `recommendationReason` genéricos; “Vigilar” no dice qué hacer | Falta una acción concreta y un criterio visible |
| Gráfica de tendencia fea | `historyChart()` dibuja un SVG manual sin eje temporal real, sin baseline de coste y con tooltip básico | Diseño correcto pero pobre; se rehace |
| Sidebar no reacciona | Solo el listener de click cambia `.active` (`app.js:503`); no hay `hashchange` ni scroll spy | Estado de navegación desconectado de la URL/sección visible |
| Próxima jornada no se activa | `data.fixtures` muestra los próximos 10 partidos de FF; no hay número de jornada ni estado | FF entrega `kickoff` pero no ronda; falta lógica de ventana/estado |
| Ficha de rival poco dinámica | `openManagerModal()` pinta todo de una vez; el filtro está fuera del modal y no hay pestañas | Componente monolítico reutilizando el filtro global |
| Sin escudo en clausulazos | El dato `clubImage` ya existe por jugador, pero el radar no lo usa; no se muestra escudo/identidad del manager | Falta render, no falta dato |
| Ofertas recibidas | El listing solo trae `numberOfBids` y `numberOfOffers`; no hay importes ni managers de ofertas en el modelo actual | Hay que verificar el payload crudo antes de prometer una sección |
| Contadores | `lockCountdown()` solo muestra días/horas, sin segundos ni hora del servidor | Falta utilidad compartida `hh:mm:ss` |

> Nota: la copia de trabajo actual tiene 2 tests de `bid_guidance` fallando
> (`test_bid_target_does_not_shrink_to_fit_available_balance` y
> `test_bid_uses_position_when_sample_is_sufficient`). Se corrigen en la Fase 0 antes de tocar
> `decisions.py`.

## 2. Principios de implementación

1. **No inventar datos.** Si la API no expone expiración, ofertas o jornada, se muestra la mejor
   aproximación etiquetada como tal, nunca un valor falso.
2. **Hora del servidor.** Todos los contadores usan `serverTime` + offset; nunca solo el reloj
   local. Formato `hh:mm:ss`; `Xd hh:mm:ss` solo si queda un día o más.
3. **Stale-while-revalidate.** Primero se pinta el último snapshot guardado; después se actualiza
   en segundo plano y se avisa en la UI.
4. **Solo lectura.** No se añaden endpoints que pujen, vendan o clausulen en LALIGA.
5. **Cambios por feature flag.** Las secciones nuevas conviven con las antiguas hasta validarlas;
   así se puede volver atrás sin revertir todo.
6. **CSS al final.** `styles.css` es una cascada acumulativa; los estilos nuevos se añaden al
   final con selectores propios, sin reordenar bloques.

## 3. Fases

### Fase 0 — Diagnóstico y red de seguridad (0,5–1 día)

- Añadir un volcado local temporal (script o endpoint solo en `127.0.0.1`) que guarde:
  - un `market()` completo con todas las claves de un listing;
  - un `league_teams()` con las claves del manager y del equipo;
  - la respuesta de jugadores con `weekPoints`;
  - cualquier endpoint de jornadas/calendario que exista.
- Corregir los 2 tests fallidos de `bid_guidance` o actualizar la expectativa documentando por qué.
- Registrar métricas de tiempo por etapa de `dashboard_data()` (`_timings`) para tener una línea
  base antes de optimizar.
- Añadir `/api/diagnostics` (solo local): edades de caché, número de llamadas, jugadores sin
  match de FF, listings sin cambio diario, duración del último snapshot.

**Hecho cuando:** hay payloads de muestra guardados fuera de git, los tests pasan y existe una
medición de carga inicial y de rebuild en caliente.

### Fase 1 — Rendimiento, persistencia y “tiempo real” (3–5 días)

Objetivo: no volver a cargar todo desde cero al entrar.

1. **Snapshot persistente en SQLite**
   - `dashboard_snapshots(league_id, account_key, payload_json, updated_at, etag)`.
   - `market_listings(league_id, listing_id, master_id, first_seen_at, last_seen_at, ...)` para
     poder calcular “24 h desde primera detección” si la API no da expiración.
   - `sync_runs(kind, started_at, finished_at, status, detail)` para saber qué se actualizó.
   - Al arrancar: servir el snapshot de SQLite inmediatamente y lanzar el rebuild en background.
2. **Partir la carga**
   - `/api/dashboard` devuelve primero lo esencial (equipo, saldo, mercado, radar, precios
     cacheados) y `stale: true` si toca refrescar.
   - Sacar del snapshot el recorrido completo de actividad: cargar solo la primera página y
     dejar el backfill en un worker; `/api/activity?page=` ya existe.
   - No bloquear la respuesta por `_sync_prices()` / `_sync_lineups()`: si la caché de 30 min
     está vigente, usar lo guardado.
3. **Actualización automática**
   - Opción recomendada: `/api/events` (SSE) con heartbeat y eventos `dashboard-updated`.
     El servidor es `ThreadingHTTPServer`, así que es viable; si se complica, usar polling
     condicional cada 20–30 s con `ETag`/`If-None-Match`.
   - El frontend deja de hacer `loadDashboard(true)` cada 5 min; solo aplica el delta o vuelve a
     pedir el snapshot cuando cambia `updatedAt`.
   - Mantener `localStorage` como caché de pintura inmediata, pero la fuente de verdad pasa a
     ser SQLite.
4. **Perfil**
   - Si el uso sigue siendo local: `profile(account_key, manager_id, manager_name, league_id,
     league_name, updated_at)` y snapshot por liga.
   - Si se quiere multiusuario real (varias personas accediendo a la misma instancia), hay que
     añadir autenticación y sesiones; **no** reutilizar el token OAuth de una persona para otra.
     Decisión pendiente (ver §6).

**Hecho cuando:** primera pintura < 1,5 s con snapshot guardado; rebuild en caliente < 3 s;
la UI se actualiza sin recargar la página; se ve claramente “actualizado hace X” y “actualizando”.

### Fase 2 — Componente compartido de alineación (3–4 días)

- Crear `web/lineup-board.js` con una función global `renderLineupBoard({ mode, formation, xi,
  bench, coaches, onSelect })`.
  - `mode: "own"` → drag & drop, capitán, reservas, acciones.
  - `mode: "readonly"` → próxima jornada y equipos rivales.
  - Estructura: campo grande + fila de suplentes + fila de entrenadores debajo.
  - El campo usa `aspect-ratio`, `clamp()` y filas proporcionales; no alturas fijas de 590 px.
  - Distribución: portero abajo; defensas/medios/delanteros repartidos por líneas; suplentes y
    entrenadores en una banda inferior con scroll horizontal solo si hace falta.
- Añadir el asset al mapa de `web.py` y al `<script>` de `index.html`; `web/*.js` ya está en
  `package-data`.
- Migrar “Mi plantilla” y “Próxima jornada” al mismo componente. El modal de rival usa el modo
  readonly.
- Mantener los IDs/clases actuales que dependen de `renderBuilder()` o crear una capa de
  compatibilidad mientras se migra.

**Hecho cuando:** ambas secciones usan el mismo componente, la cancha es más grande, se ven
suplentes y entrenadores, y no hay scroll horizontal a 360 px.

### Fase 3 — Mi plantilla (2 días)

- Sustituir el layout actual por `renderLineupBoard` en modo `own`.
- Mejorar la distribución por líneas y el espacio entre jugadores.
- Debajo del campo: suplentes agrupados por posición y entrenadores.
- Mantener drag & drop, capitán, reserva por posición y guardado de borrador.
- Mostrar en cada jugador: valor, cambio diario y P/L con color verde/rojo.
- Resumen de plantilla: valor total, cambio diario real (con fuente) y cobertura de precios.

**Hecho cuando:** el XI se puede editar igual que antes, los suplentes/entrenadores se ven sin
abrir otra vista y el resumen no mezcla cambio de precio con movimientos de mercado.

### Fase 4 — Mercado 24 h (2–3 días)

1. **Verificar expiración**
   - Inspeccionar el payload de `market()`: buscar `createdAt`, `expiresAt`, `endTime`,
     `remainingSeconds`, `marketType`, etc.
   - Si existe: contador desde la hora del servidor hasta `expiresAt`.
   - Si no existe: guardar `first_seen_at` en `market_listings` y mostrar “24 h desde que lo
     detectamos”, nunca “expira en” como si fuera dato del juego.
2. **Auditar nombres y duplicados**
   - Panel de diagnóstico: listings totales, con match FF, sin match, duplicados por `masterId`.
   - Revisar `nickname` vs `name` y añadir alias solo cuando haya una coincidencia única
     demostrada; acompañar cada alias de test.
   - No ocultar filas sin `dailyChange`: mostrarlas con “sin cambio FF” y permitir filtrarlas.
     Hoy `web.py` las elimina y eso explica parte del “faltan/sobran jugadores”.
3. **Rediseñar cards**
   - Contador `hh:mm:ss` (o `Xd hh:mm:ss`) visible.
   - Precio de salida vs valor de mercado, tendencia, dueño, cláusula y recomendación.
   - Estado vacío claro cuando no hay listings.
   - Hover y transición suaves; sin recargar toda la sección para actualizar un contador.

**Hecho cuando:** los conteos del mercado cuadran con el payload, no hay duplicados y el
contador no se reinicia al cambiar de filtro.

### Fase 5 — Ficha del jugador (3 días)

- **Un solo precio principal.** Eliminar el bloque duplicado de “PRECIO DE SALIDA”; definir una
  jerarquía:
  1. precio actual / valor de liga;
  2. coste de compra (propio o atribuido);
  3. P/L en verde/rojo.
- Mantener solo las cards importantes: precio, inversión/P&L, cláusula y tendencia. Máximo y
  mínimo de 30 días pasan al pie de la gráfica, no a cards sueltas.
- Reescribir la card de recomendación: una frase de acción (“Pujar hasta X”, “Esperar”,
  “Vender”), confianza y evidencia. Eliminar “Vigilar” sin explicación.
- **Gráfica 2.0**:
  - área con degradado, línea principal, baseline del coste de compra;
  - tramos verdes/rojos según suba o baje;
  - eje Y con importes, eje X con fechas reales;
  - selector 7/30 días, tooltip con crosshair y animación de entrada;
  - estado vacío honesto si solo hay un punto.
- Añadir hover/animaciones a cards y botones, respetando `prefers-reduced-motion`.

**Hecho cuando:** no aparece dos veces el mismo precio, el P/L se lee de un vistazo y la
gráfica se entiende sin explicación externa.

### Fase 6 — Clausulazos a vigilar (2 días)

Reescribir el orden con una regla explícita y testeable:

1. **Grupo A — Desbloqueados ahora.** Orden: `dailyChange` descendente (mayor subida primero).
   Si no hay cambio diario, usar `trend7d` y marcar “sin dato diario”.
2. **Grupo B — Próximos a desbloquearse.** Solo los que se desbloquean en < 24 h, ordenados por
   tiempo restante ascendente; dentro de cada tramo, subida antes que bajada.
3. **Grupo C — Bloqueados más lejos.** Orden por fecha de desbloqueo y luego por tendencia.
4. **Grupo D — Sin cláusula o sin datos.** Al final, separados visualmente.

En cada card:

- contador `hh:mm:ss` hasta el desbloqueo, en vivo;
- escudo del club (`clubImage`) y, si el dato existe, identidad/escudo del manager (premium);
- frase corta de “por qué está aquí” (subida, titularidad, media, cláusula bajo valor);
- cláusula vs valor y sobreprecio, con color;
- CTA claro: “Ver ficha” / “Clausulable” / “Bloqueado”.

Añadir tests del comparador con casos: desbloqueado que sube, desbloqueado que baja, bloqueo en
2 h, bloqueo en 3 días, sin cláusula.

**Hecho cuando:** el primer card es siempre la mejor opción desbloqueada y con mayor subida, y
el orden se mantiene al pasar el tiempo sin recargar.

### Fase 7 — Ofertas recibidas y decisiones de venta (2–3 días)

- **Primero verificar la API.** Buscar en el listing un array de ofertas con importe/manager.
  - Si existe: sección “Ofertas recibidas” con importe, comprador (si se publica), fecha y
    recomendación vender/mantener.
  - Si no existe: mostrar “interés recibido” con `numberOfBids`/`numberOfOffers` y aclarar que
    la API no publica importes. No inventar ofertas.
- Motor de venta explicable: P/L actual, tendencia diaria/7 días, probabilidad de titularidad,
  calendario, profundidad de plantilla y cláusula.
- Cada recomendación debe incluir motivo y confianza; ordenar por urgencia, no por precio.

**Hecho cuando:** la sección distingue claramente “oferta real” de “interés” y cada
recomendación se puede justificar con los datos de la ficha.

### Fase 8 — Ficha del manager / equipo rival (2–3 días)

- Rediseñar el modal:
  - cabecera con nombre, posición, puntos, valor y cambio diario/24 h;
  - pestañas por posición: Todos · POR · DEF · MED · DEL · ENT;
  - filtro en la esquina superior derecha: Todos / Subiendo / Bajando;
  - buscador y orden (precio, cambio diario, puntos, P/L);
  - contador `hh:mm:ss` cuando aplique;
  - escudo del club en cada jugador y escudo/identidad del manager si el plan premium lo expone.
- Cada pestaña muestra su propio total y número de jugadores.
- Reutilizar `renderLineupBoard` en modo readonly para una vista “once probable” si el rival
  tiene alineación.
- Arreglar el filtro: hoy `#manager-trend-filter` vive fuera del modal y se comparte con la
  sección; el modal debe tener su propio estado.

**Hecho cuando:** cambiar de pestaña no cierra el modal, el filtro afecta solo al rival abierto
y se ve el escudo sin romper el layout móvil.

### Fase 9 — Próxima jornada (2 días)

- Verificar si LALIGA expone ronda/jornada y estado del partido. Si no, derivar la ventana:
  - activar la sección cuando todos los partidos de la jornada anterior hayan terminado
    (`kickoff + 2 h` como margen conservador);
  - mostrar solo la siguiente ventana con onces probables;
  - ocultar partidos ya jugados y no mostrar “próxima jornada” si aún no hay datos.
- Mostrar el estado (“Jornada en curso”, “Próxima jornada”, “Datos pendientes”) y la hora de
  actualización.
- Usar `renderLineupBoard` en modo readonly para ambos equipos, con suplentes y entrenadores.
- Auto-refrescar al terminar el último partido, sin recargar la página.

**Hecho cuando:** la sección cambia sola al terminar la jornada y no muestra partidos viejos.

### Fase 10 — QA, rendimiento y documentación (2 días)

- Tests nuevos:
  - `formatCountdown` (días, horas, segundos, negativo);
  - orden del radar (4 grupos);
  - matching y alias (falsos positivos y negativos);
  - reconciliación del cambio diario (FF vs teamValue);
  - snapshot persistente y `ETag`;
  - activación de jornada.
- Revisión manual en 360, 768 y 1440 px; teclado; `prefers-reduced-motion`.
- Medir: tiempo de primera pintura, tiempo de rebuild, número de llamadas a LALIGA, % de
  jugadores con match FF, % de listings con cambio diario.
- Actualizar `README.md` y `docs/data-sources.md` con las limitaciones nuevas (o eliminadas).

## 4. Orden recomendado y dependencias

```text
F0 Diagnóstico
  └─ F1 Rendimiento/persistencia
       └─ F2 Componente de alineación
            ├─ F3 Mi plantilla
            ├─ F9 Próxima jornada
            └─ F8 Ficha de rival
  └─ F4 Mercado 24 h
  └─ F5 Ficha del jugador
  └─ F6 Clausulazos
  └─ F7 Ofertas/ventas (depende de verificar la API)
F10 QA al cerrar cada bloque, y una pasada final
```

**Quick wins que se pueden hacer en paralelo desde el día 1**

- Arreglar el sidebar (`hashchange` + sección visible).
- Quitar el duplicado de “PRECIO DE SALIDA”.
- Añadir `formatCountdown` compartido y usarlo en cláusulas.
- Mostrar u ocultar la entrada de IA según su estado real (410).
- Cambiar “Vigilar” por una acción concreta.

## 5. Criterios de aceptación globales

- Ninguna métrica se muestra sin fuente y sin fecha.
- Ningún contador depende solo del reloj del navegador.
- Ninguna sección nueva llama a LALIGA por card.
- La carga inicial usa el snapshot guardado y no bloquea la UI.
- Los tests pasan; cualquier cambio de matching o de precio añade un test.
- La app sigue siendo de solo lectura y escuchando solo en `127.0.0.1`.

## 6. Decisiones tomadas

1. **Local monousuario.** Perfil y snapshots en SQLite bajo `%LOCALAPPDATA%`. No se añadió
   autenticación: la app sigue escuchando solo en `127.0.0.1` y el token OAuth sigue en
   Windows Credential Manager vía `keyring`.
2. **IA desactivada.** No hay entrada visible a IA mientras `/api/ai-advice` y `/api/ai-test`
   devuelvan 410. Reactivarla es un cambio de producto deliberado.
3. **Ofertas = mis anuncios.** Solo se listan listings `marketPlayerTeam` cuyo
   `sellerTeam.id` es mi equipo. La API publica el número de ofertas, no su importe: se compara
   `salePrice` (precio publicado en mi anuncio) con `marketValue` y se recomienda vender solo si
   el primero es mayor. La UI lo etiqueta como “precio ofrecido” con una nota de alcance.
4. **Contadores con caducidad real.** Cada listing trae `expirationDate`; el contador se calcula
   contra la hora del servidor. `first_seen_at` queda solo como fallback si el campo desaparece.
5. **Identidad de manager.** No se encontró un campo de escudo de manager confirmado: se usa el
   escudo del club (`clubImage`) y no se inventa identidad.
6. **Separación de métricas.** El cambio diario de FF y la variación de `teamValue` (que incluye
   fichajes) se etiquetan por fuente; no se presentan como lo mismo.

## 7. Riesgos

- La API de LALIGA no es oficial: cualquier campo puede desaparecer; por eso la Fase 0 y el
  modo degradado son obligatorios.
- El scraping de FutbolFantasy impone 1,2 s entre peticiones; no paralelizar sin respetar el
  límite ni el `robots.txt`.
- Un snapshot persistente puede quedar obsoleto: siempre mostrar `updatedAt` y permitir refresh
  manual.
- `styles.css` y `app.js` son acumulativos; los cambios visuales deben ir al final y probarse
  en las tres anchuras para no romper secciones antiguas.
- El cálculo de P/L depende de actividad que no confirma comprador/vendedor; mantener la
  etiqueta de confianza y no presentarlo como certeza.
