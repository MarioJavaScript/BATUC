# BATUC: plan del proyecto

25 dic 2026

BATUC (nombre clave) es un tablero del agua de Sonora: muestra cómo está cada presa, si eso es normal para la fecha, quién depende de ella y hacia dónde puede ir. Se construye con Python, Rust y el sistema visual de SunCity.

**Por qué BATUC:** es uno de los [tres pueblos que quedaron bajo el agua](https://en.wikipedia.org/wiki/Lake_Novillo) al construirse la presa El Novillo, que empezó a operar en 1964. El nombre recuerda que detrás de cada presa hay gente de Sonora.

## El problema

**El dato del agua existe, pero no ayuda a decidir.** Un porcentaje suelto no dice si es bueno o malo, si va subiendo o bajando, ni a quién le afecta.

El Novillo lo muestra bien: bajó de 53.1% a 35.5% en las siete semanas que terminan el 23 de diciembre de 2026. En la misma fecha, lo típico desde 1991 es 67%. Quien solo lee “35%” no ve ninguna de las dos cosas.

Hay tres fallas concretas:

1. **La fuente nacional se detuvo.** El monitoreo del SINA de Conagua [no da lecturas nuevas desde el 23 de abril de 2025](https://reservoirs.earth/transparency-index/mexico).
2. **Los porcentajes no siempre son comparables.** El 19 de noviembre, un reporte de prensa puso a El Novillo en [1,358.4 millones de m³ y 45%](https://www.meganoticias.mx/obregon-navojoa/noticia/presa-del-oviachic-llega-al-30-y-presas-de-sonora-al-40/790180). Con la capacidad del catálogo del SINA, ese mismo volumen es 48%.
3. **El nivel no se conecta con la gente.** En Hermosillo, [entre 60 y 65% del agua viene de pozos y cerca de 35% del acueducto de El Novillo](https://www.uniradioinforma.com/gobierno/hermosillo-contara-agua-suficiente-verano-asegura-organismo-operador-n893053). La presa que se ve desde la ciudad está en 0.4%, y ese nivel no explica por sí solo el abasto.

## La solución

Una página pública que responde cuatro preguntas por presa, por cuenca y por ciudad:

| Pregunta | Qué muestra BATUC |
| --- | --- |
| ¿Cuánta agua hay? | Volumen, porcentaje, fecha de la lectura y fuente |
| ¿Es normal? | Comparación con la misma semana de todos los años desde 1991 |
| ¿A quién le afecta? | Ciudades y distritos de riego que usan esa agua |
| ¿Qué puede pasar? | Rango probable a 4 y 12 semanas, con su error a la vista |

Para el gobierno se agrega un panel con alertas, reporte semanal en PDF y descarga de datos.

### Qué lo hace distinto

Ya existe [Sinagua](https://www.sinagua.org), un sitio ciudadano nacional que incluye presas. BATUC no compite en cobertura. Se enfoca en Sonora y agrega dependencia por ciudad, proyección con error medido, alertas y reportes listos para una dependencia.

## Para quién es

- **Gente de Sonora:** saber en diez segundos cómo está su agua, sin términos técnicos.
- **Organismos de agua y municipios:** anticipar temporadas difíciles y comunicar con datos.
- **Agricultura y ganadería:** seguir las presas del Yaqui y del Mayo durante el ciclo.
- **Protección Civil:** ver qué presas van llenas y subiendo rápido en temporada de lluvias.
- **Prensa y universidades:** descargar series limpias y citables.

## Funcionalidades

### Versión 1: lo indispensable

1. **Mapa de Sonora en 3D.** Cada presa es una columna: el contorno es su capacidad y el relleno es su agua.
2. **Ficha por presa.** Porcentaje, volumen, cambio en 7 días, 30 días y un año, municipio, río y usos.
3. **¿Es normal?** Nivel de hoy contra la misma semana de todos los años desde 1991.
4. **Línea del tiempo.** Reproduce de 1991 a hoy y se ve cómo se vacían y se llenan las presas.
5. **Vista por cuenca.** Yaqui, Mayo, Sonora, Mátape y Altar, con su total.
6. **Sello de frescura.** Fecha de cada lectura; si es vieja, se avisa en grande.
7. **Descarga.** CSV por presa, con fuente y fecha.

### Versión 2: lo que la hace útil para decidir

1. **¿De dónde viene tu agua?** Eliges tu ciudad y ves sus fuentes. Empieza con Hermosillo.
2. **Proyección.** Rango probable a 4 y 12 semanas, nunca un número solo.
3. **¿Y si se repite un año?** Eliges un año pasado y ves cómo quedaría la presa si se repite desde el nivel de hoy.
4. **Alertas.** Correo o Telegram cuando una presa cruza un nivel o cambia muy rápido.
5. **Reporte semanal en PDF.** Dos páginas, listo para una junta o un boletín.

### Versión 3: con un aliado del gobierno

1. Capas de sequía, lluvia y acuíferos.
2. Panel privado con umbrales definidos por la dependencia.
3. Niveles de pozos y sectores de la ciudad, solo si la dependencia comparte esos datos.

### Lo que BATUC no va a afirmar

- No predice tandeos ni cortes de agua.
- No opina sobre la seguridad de una presa ni sustituye avisos de Conagua o Protección Civil.
- No dice “quedan X días de agua”: falta conocer extracciones, evaporación y agua no aprovechable.
- No inventa datos: si no hay lectura, se ve el hueco.

## Los datos

Hay datos suficientes para la versión 1: nueve presas de Sonora con lectura del 23 de diciembre de 2026. Ocho tienen historia semanal desde 1991 o 1993; Dique 10, desde 2019. Juntas guardan 3,213 de 8,196 millones de m³, o 39.2%.

| Presa | Río | Volumen (millones de m³) | Llenado | Mediana histórica de la fecha | Hace un año |
| --- | --- | --- | --- | --- | --- |
| Oviáchic | Yaqui | 1,084.8 | 35.9% | 54% | 20.2% |
| El Novillo | Yaqui | 1,004.5 | 35.5% | 67% | 39.0% |
| Mocúzari | Mayo | 544.4 | 45.4% | 51% | 50.6% |
| La Angostura | Bavispe (Yaqui) | 514.0 | 73.1% | 90% | 63.1% |
| Dique 10 | Canal Alto Oviáchic | 31.4 | 83.6% | 96% | 85.9% |
| Punta de Agua | Mátape | 12.6 | 78.0% | 58% | 56.8% |
| Santa Teresa | Altar | 10.9 | 26.2% | 45% | 10.2% |
| El Molinito | Sonora | 10.0 | 8.2% | 11% | 9.6% |
| Abelardo L. Rodríguez | Sonora | 0.8 | 0.4% | 0.5% | 0.5% |

Cifras calculadas con los datos de Conagua que publica procesados el [repositorio de Sinagua](https://github.com/Exmachia/Sinagua) (código MIT). El porcentaje usa la capacidad ordinaria del catálogo del SINA.

**Falta la presa Bicentenario (Los Pilares), del río Mayo.** No está en ese catálogo, pero el Organismo de Cuenca Noroeste sí la reporta: tenía [7% el 10 de noviembre](https://primeraplana.digital/presas-de-sonora-almacenan-43-2-de-su-capacidad-superan-nivel-de-2025/). Conseguir su serie es tarea de la Fase 0.

### Fuentes

| Fuente | Para qué | Estado |
| --- | --- | --- |
| SIH de Conagua, un CSV por presa | Lectura diaria | Sinagua la usa y llega al 23 de diciembre. No pude abrirla desde mi entorno: se confirma en la Fase 0 |
| Histórico SINA 1991 a abril de 2025 | Historia y comparación | Disponible en el repositorio de Sinagua |
| Boletín del Organismo de Cuenca Noroeste | Respaldo, Bicentenario y cotejo | Citado por la prensa; falta ubicar el archivo original |
| Datos abiertos de Sonora, almacenamiento desde 1941 | Alargar la historia | Aparece en su catálogo; falta abrirlo y revisar su calidad |
| Monitor de Sequía y lluvia del SMN | Capas de la versión 3 | Por verificar |

**El estado del SIH no es claro:** un [análisis independiente](https://reservoirs.earth/transparency-index/mexico) dice que su servidor FTP ya no responde. Sinagua descarga por la web, que es otra ruta. Por eso es lo primero que se prueba.

### Reglas de calidad

1. Se guarda el archivo original de cada descarga, con fecha y huella, antes de tocarlo.
2. El volumen es el dato principal. El porcentaje siempre se calcula con una sola capacidad, y se dice cuál.
3. Un valor imposible (negativo o mayor al máximo de la presa más 5%) se aparta y se registra.
4. Un salto raro se marca como dudoso; no se borra en silencio.
5. Si la descarga falla o trae datos más viejos, se conserva lo anterior y se avisa.
6. Lectura de más de 3 días: aviso amarillo. Más de 7 días: aviso rojo.
7. “Normal” y “bien” son cosas distintas. La Abelardo L. Rodríguez está en 0.4%, y eso es lo típico desde 1991: se muestra nivel y comparación juntos.

## Stack y arquitectura

Python se encarga de los datos, Rust de los cálculos y del servidor, y la web reutiliza SunCity.

```mermaid
flowchart TD
  F["Fuentes oficiales: SIH, histórico SINA, boletín del Noroeste, datos abiertos de Sonora"] --> I["ingesta (Python)"]
  I --> B[("SQLite")]
  B --> S["servidor (Rust)"]
  B --> A["avisos (Python)"]
  S --> W["web"]
  A --> P["Suscriptores"]
  N["nucleo (Rust)"] -.-> S
  N -. WebAssembly .-> W
```

Las líneas punteadas son el mismo núcleo usado dos veces: dentro del servidor y dentro del navegador, compilado a WebAssembly. Así el simulador responde al instante y nunca da un número distinto al de la API.

| Pieza | Tecnología | Por qué |
| --- | --- | --- |
| Ingesta | Python 3, httpx, pandas | Lo más práctico para CSV irregulares, limpieza y cotejos |
| Núcleo | Rust, compilado también a WebAssembly | Un solo cálculo, con pruebas, para servidor y navegador |
| Servidor | Rust con Axum | Un programa, poca memoria, fácil de instalar en una dependencia |
| Base | SQLite | Son nueve presas y una escritura al día. PostgreSQL solo si un piloto lo pide |
| Web | HTML, CSS y JavaScript con MapLibre | Es lo que ya usa SunCity; cambiarlo sería rehacerlo |
| Reporte | Python a PDF | Mismo dato, formato para junta |
| Automatización | GitHub Actions o cron del servidor | Descarga diaria y pruebas |

El volumen de datos es pequeño y Python solo también podría. Rust se justifica por el simulador en el navegador, los tipos estrictos en los cálculos y la instalación sencilla.

### Carpetas

```
batuc/
  CLAUDE.md
  .claude/          settings.json y agents/
  docs/             PLAN.md, DECISIONES.md, DATOS.md, METODO.md
  ingesta/          Python: descarga, limpieza, cotejo
  avisos/           Python: alertas y PDF
  nucleo/           Rust: cálculos, sin red ni base
  servidor/         Rust: API y archivos web
  web/              interfaz
  datos/            originales y base (fuera de Git)
```

### API

| Ruta | Devuelve |
| --- | --- |
| `GET /api/presas` | Todas, con última lectura y comparación |
| `GET /api/presas/{clave}` | Ficha completa |
| `GET /api/presas/{clave}/serie?desde=&hasta=` | Historia |
| `GET /api/presas/{clave}/proyeccion` | Rango a 4 y 12 semanas y su error |
| `GET /api/cuencas` | Totales por cuenca |
| `GET /api/ciudades/{id}` | Fuentes de agua, con fecha y quién lo dijo |
| `GET /api/estado` | Última descarga y problemas |

### Proyección

El método toma los cambios que hubo en esa misma época en años anteriores y los aplica al nivel de hoy. Lo probé con datos de 2010 a 2026, usando en cada fecha solo lo que ya se conocía.

| Presa | Error medio a 4 semanas | Error medio a 12 semanas | Si solo se repite el nivel de hoy, a 12 semanas |
| --- | --- | --- | --- |
| El Novillo | 4.1 puntos | 8.7 puntos | 11.4 puntos |
| Oviáchic | 3.8 puntos | 9.2 puntos | 13.5 puntos |
| Mocúzari | 4.1 puntos | 10.0 puntos | 22.0 puntos |
| La Angostura | 3.1 puntos | 7.6 puntos | 9.9 puntos |

Sirve para 4 y 12 semanas en estas cuatro. En Punta de Agua el error a 12 semanas es de 20.6 puntos, así que ahí no se publica. En Oviáchic el rango de 80% solo acertó 64% de las veces a 12 semanas: hay que ampliarlo antes de mostrarlo.

## Frontend

La base es la escena de Hermosillo de [SunCity 2.0.0](https://github.com/elproshaitron-stack/SunCity): mapa nocturno a pantalla completa, vidrio encima y una sola familia tipográfica, Archivo.

### Qué se conserva

- `tokens.css`, `componentes.css`, `termico.css` y el juego de íconos.
- El motor 3D `escena.js` sobre MapLibre.
- La distribución: título y consola abajo a la izquierda, buscador, controles del mapa y expediente lateral.
- En celular abre con una fotografía de la escena y el 3D se enciende con un botón.

### Qué cambia

- **Tema nuevo, `tema-agua`.** El azul es agua y el tono cálido es faltante. La interfaz sigue sin color propio.
- **Columna por presa.** Todas miden lo mismo de alto, porque la altura es porcentaje. El ancho crece con la capacidad, para que Oviáchic no borre a Punta de Agua.
- **Lleno y hueco.** Relleno es agua; contorno vacío es lo que falta; una marca indica lo típico de la fecha.
- **Base real.** Imagen satelital de Sonora en tono nocturno, con los ríos encendidos.
- **Pines tipo píldora** con nombre y porcentaje.
- **Logo propio.** La torre de un templo asomando del agua, dibujada en una sola línea. Funciona como ícono de la app y como marcador del nivel.

### Pantallas

1. **Sonora:** mapa, total estatal y qué cambió esta semana.
2. **Presa:** número grande, barra contra lo normal, historia, proyección y simulador.
3. **Mi ciudad:** de dónde viene el agua y cómo está cada fuente.
4. **Reporte:** vista previa y descarga del PDF.
5. **Método:** fuentes, límites y glosario en palabras sencillas.

### Reglas

- Sin emojis; solo íconos dibujados.
- Se lee bien desde 360 px de ancho y con teclado.
- Ningún dato depende solo del color.
- Meta de rendimiento móvil: 90 en Lighthouse, la misma que pide SunCity.

## Agentes de Claude Code

Opus 5.6 dirige y revisa, Haiku explora, Sonnet 5.6 escribe el código y un segundo Opus 5.6 hace el frontend.

| Rol | Modelo | Hace | No hace |
| --- | --- | --- | --- |
| Orquestador (sesión principal) | Opus 5.6 | Parte la fase en tareas, reparte, revisa cambios y pruebas | Escribir módulos completos |
| `Explore` | Haiku 5.5 | Buscar archivos, leer código y resumir | Editar |
| `codigo` | Sonnet 5.6 | Python, Rust, base, API y pruebas | Tocar `web/` |
| `frontend` | Opus 5.6 | Todo lo de `web/`: escena, paneles, celular | Cambiar cálculos o la API |

Claude Code ya trae un agente `Explore`, pero usa el modelo de la sesión. Al crear uno con el mismo nombre, [el tuyo lo reemplaza](https://code.claude.com/docs/en/sub-agents) y corre en Haiku.

La configuración ya está en `CLAUDE.md`, `.claude/settings.json` y `.claude/agents/`.

## Fases

Las fases van en orden. Cada una se cierra con pruebas que Claude Code puede correr solo. Lo que necesita gente o tiempo real queda como pendiente y no detiene el trabajo.

| Fase | Qué se hace | Se cierra cuando | Pendiente del autor |
| --- | --- | --- | --- |
| 0. Comprobar datos | Probar SIH, boletín del Noroeste y datos abiertos de Sonora | `docs/DATOS.md` dice qué funciona hoy, con evidencia, y hay fuente elegida y respaldo | Ver que la fuente funcione cinco días seguidos |
| 1. Ingesta | Descarga, limpieza, base e historia desde 1991 | Repetir la descarga no duplica nada y diez lecturas al azar coinciden con el original | Programar la tarea diaria |
| 2. Núcleo y API | Porcentajes, comparación, cuencas y rutas | Los números de Rust coinciden con un cálculo aparte en Python | Ninguno |
| 3. Frontend | Mapa, ficha, línea del tiempo, mi ciudad, método y celular | Capturas revisadas a 360, 768 y 1440 px, sin errores en consola, y se usa con teclado | Mostrarlo a cinco personas ajenas |
| 4. Proyección y simulador | Rangos, prueba con el pasado y "si se repite un año" | El rango de 80% acierta entre 75 y 85%; la presa que no cumple no muestra proyección | Ninguno |
| 5. Avisos y reporte | Alertas y PDF semanal | Una alerta simulada sale una sola vez y el PDF se genera con un comando | Crear el bot o correo y poner sus claves en `.env` |
| 6. Preparar la publicación | Imagen de Docker, respaldo, README y guion de la demo | Todo arranca desde cero siguiendo el README | Dominio, servidor y publicación |

**Si el SIH no responde,** se usan los datos del repositorio de Sinagua (código MIT, datos de Conagua), con su fecha y crédito. La página avisa cuándo fue la última lectura. Nunca se rellena con datos inventados.

## Cómo ofrecerlo al gobierno

Primero se publica gratis y funcionando; después se ofrece un piloto. Es más fácil decir que sí a algo que ya se puede abrir en el celular.

1. **Página pública abierta.** Da confianza y uso real que se puede mostrar.
2. **Aval académico.** Un profesor de la Unison que revise el método y firme sus observaciones.
3. **Piloto de 90 días con una sola dependencia,** con objetivo y responsable por escrito.
4. **Servicio pagado:** panel privado, alertas a su medida, reportes y soporte.

| A quién | Qué le interesa |
| --- | --- |
| Agua de Hermosillo | Estado de El Novillo y mensajes claros para la ciudad |
| Comisión Estatal del Agua | Vista de todo el estado y reporte semanal |
| Protección Civil | Presas llenas y subidas rápidas en temporada de lluvias |
| Distritos de riego del Yaqui y del Mayo | Seguimiento del ciclo agrícola |

La frase para presentarlo: “Hoy el dato del agua está regado en reportes. Aquí cualquiera ve cuánta hay, si es normal y a quién le toca”.

Antes de cobrar, conviene preguntar a la dependencia cómo contrata y revisarlo con un contador o abogado.

## Cómo sabremos que funciona

- La lectura tiene menos de 48 horas en al menos 95% de los días en que la fuente publica.
- Cero cifras publicadas sin fuente y fecha.
- Cuatro de cada cinco personas explican bien el estado de una presa tras verla 30 segundos.
- Una dependencia acepta el piloto en los tres meses después de publicar.

## Riesgos

| Riesgo | Qué se hace |
| --- | --- |
| La fuente cambia o deja de publicar | Respaldo, copia de cada original y aviso visible de fecha |
| Cifras distintas a las de la prensa | Mostrar volumen y explicar qué capacidad se usó |
| Se confunde con un sitio oficial | Decir “proyecto independiente” y no usar logos de gobierno |
| Una proyección se toma como promesa | Siempre rango, error y fecha |
| Uso político | Mismo formato para todos los años y gobiernos, sin opiniones |
| El alcance crece demasiado | Nada de la versión 3 sin un aliado confirmado |

## Decisiones pendientes

- [ ] Elegir la primera dependencia para el piloto
- [ ] Aclarar el dato de Hermosillo: Agua de Hermosillo habla de 35% por el acueducto y la [Comisión Estatal del Agua de 25%](https://www.elimparcial.com/son/hermosillo/2026/08/03/aclara-cea-reduccion-momentanea-en-el-acueducto-independencia/). Mientras tanto se muestran las dos, con fecha
