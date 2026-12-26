# Avance

Última actualización: 25 de diciembre de 2026.

| Fase | Estado |
| --- | --- |
| 0. Comprobar datos | **Cerrada** el 25 dic 2026 |
| 1. Ingesta | **Cerrada** el 25 dic 2026 |
| 2. Núcleo y API | **Cerrada** el 25 dic 2026 |
| 3. Frontend | **Cerrada** el 25 dic 2026 |
| 4. Proyección y simulador | **Cerrada** el 25 dic 2026 |
| 5. Avisos y reporte | **Cerrada** el 25 dic 2026 |
| 6. Preparar la publicación | **Cerrada** el 25 dic 2026 |

## Preparación

| Herramienta | Encontrada |
| --- | --- |
| Rust | 1.100.1, con `clippy` y `rustfmt` |
| Python | 3.15.0; entorno en `.venv` |
| Node | 26.12.0 |
| git | 2.55.0 |
| Docker | 29.9.2 instalado, pero el motor estaba apagado |

- El destino WebAssembly de Rust no estaba: se bajó una copia local en `.herramientas/` (decisión D17).
- A esta máquina le falta el SDK de Windows en su lugar normal y cargo no encontraba el enlazador de C++. Se resolvió con `.cargo/config.toml`, local y fuera de Git, que apunta a lo que ya estaba instalado: el compilador de Visual Studio Community y las bibliotecas de `D:\DevTools\WindowsSDK`. No se instaló nada. En una máquina con las herramientas de C++ completas ese archivo sobra.
- En esta máquina `pip` falla con "WinError 649" porque el PATH del sistema tiene una carpeta rota de otro programa. Se resuelve con `--no-warn-script-location`; no se tocó el PATH.

## Fase 0. Comprobar datos

**Condición:** `docs/DATOS.md` dice qué funciona hoy, con evidencia, y hay fuente elegida y respaldo. **Cumple.**

| Tarea | Quién | Resultado |
| --- | --- | --- |
| Explorar Sinagua y SunCity | `Explore` (dos en paralelo) | Formatos, reglas de limpieza, motor 3D y licencias |
| Probar el SIH y sus nueve CSV | Orquestador | Con `curl`, 403 en todos. Media hora después abrió para la ingesta, con la misma identificación. Trae volumen diario, extracción, lluvia y evaporación |
| Boletín del Noroeste | Orquestador | Funciona: 13 ediciones leídas, la última del 17 dic 2026 |
| Datos abiertos de Sonora | Orquestador | Funciona: 1941 a 2024, falta la década 1960 (404 en el portal) |
| Serie de Bicentenario | Orquestador | Encontrada: 2023 a 2024 diaria, después solo boletines |
| Escribir `DATOS.md` y `DECISIONES.md` | Orquestador | Listos |

Evidencia: las respuestas originales están en `datos/originales/fase0/` (fuera de Git) y la tabla de códigos HTTP en `docs/DATOS.md`.

Los nueve renglones de la tabla del plan se reprodujeron con los datos de Sinagua: total 3,213.4 de 8,195.5 hm³, 39.2%. El SIH mostró después que siete de esas nueve lecturas, fechadas el 23 de diciembre, son del 22.

## Fase 1. Ingesta

**Condición:** repetir la descarga no duplica nada y diez lecturas al azar coinciden con el original. **Cumple.**

| Tarea | Agente | Archivos |
| --- | --- | --- |
| Catálogos de presas, fuentes, boletines y usuarios | Orquestador | `ingesta/catalogo/` |
| Descarga con originales, huella y límite de velocidad | `codigo` | `ingesta/descarga.py` |
| Lectores por fuente | `codigo` | `ingesta/fuentes.py` |
| Limpieza y cotejo | `codigo` | `ingesta/limpieza.py` |
| Base SQLite | `codigo` | `ingesta/base.py`, `ingesta/__main__.py` |
| Pruebas | `codigo` | `ingesta/pruebas/`, `pyproject.toml`, `requirements.txt` |
| Revisión y cierre | Orquestador | Este documento |

**Evidencia**

| Comando | Resultado |
| --- | --- |
| `python -m ingesta`, primera vez | 49,607 lecturas nuevas en 47 s; código 0 |
| `python -m ingesta`, segunda y tercera vez | 49,607 guardadas, **0 nuevas**; código 0; ningún renglón repetido |
| 22 lecturas al azar contra su original, con un programa aparte que no usa el código de la ingesta | **22 de 22** iguales |
| `ruff check .` y `ruff format --check .` | Sin avisos |
| `pytest` | 38 pasan |

De 49,607 lecturas, 4 se apartaron por imposibles y 4 quedaron marcadas como dudosas. Hay 93 discrepancias entre fuentes; 50 son el error del SINA en El Novillo y 37 diferencias chicas en Dique 10.

**Correcciones en la revisión:** la prueba contra originales leía el volumen del SIH en una columna fija y la Abelardo L. Rodríguez lo trae en otra; ahora la busca por nombre. El código de salida ya cuenta al SIH como fuente vigente.

**Fallas en el camino:** GitHub contestó 503 en una parte de las peticiones; se resolvió con hasta 5 intentos y espera creciente. Una corrida quedó huérfana al interrumpir una prueba; se detuvo y se borró lo que generó, así que Sinagua y Sonora recibieron una tanda de más.

## Fase 2. Núcleo y API

**Condición:** los números de Rust coinciden con un cálculo aparte en Python. **Cumple.**

| Tarea | Agente | Archivos |
| --- | --- | --- |
| Cálculos puros y sus pruebas | `codigo` | `nucleo/` |
| Servidor, rutas y archivos web | `codigo` | `servidor/`, `Cargo.toml` |
| Cotejo contra pandas y contra la tabla del plan | `codigo` | `pruebas/` |
| Compilar a WebAssembly | Orquestador | `web/nucleo.wasm` |
| Revisión y cierre | Orquestador | Este documento |

**Evidencia**

| Comando | Resultado |
| --- | --- |
| `cargo fmt --check` y `cargo clippy --all-targets -- -D warnings` | Sin avisos |
| `cargo test`, al cerrar esta fase | 18 pasan: 12 del núcleo y 6 de la API |
| `pytest pruebas` | 4 pasan: Rust contra pandas, con margen de 0.000000001 |
| Contraste del orquestador, con un tercer programa | **587 comparaciones, 0 diferencias**: niveles, cambios, lo normal, bandas y totales |
| El mismo cálculo en WebAssembly | 40 casos, 0 diferencias |
| Tabla por año (`anios`, decisión D29) contra un cálculo aparte | 299 renglones de las diez presas, 0 diferencias |

**Contra la tabla de presas del plan.** De 36 celdas, 29 coinciden y 7 difieren. Se probó con las lecturas hasta el 22 y hasta el 23 de diciembre (`pytest pruebas/test_tabla_del_plan.py -s` imprime la tabla completa).

| Diferencia | Por qué |
| --- | --- |
| Volumen y llenado coinciden, pero con el día **22** y no con el 23 (La Angostura, con el 23) | El plan salió de Sinagua, que puso fecha del 23 a lecturas del 22. El Novillo ya tenía 992.2 millones de m³ el 23, no 1,004.5 |
| Hace un año, en cinco presas (0.1 a 0.8 puntos) | El plan usó la lectura del 24 de diciembre de 2025, la del miércoles; ahora hay una diaria y se usa la del mismo día |
| Mediana de Dique 10: 91%, no 96% | El SIH trae su historia desde antes de 2019 |
| Mediana de La Angostura: 89%, no 90% | Redondeo: el valor es 89.46; el plan partió de porcentajes ya redondeados |

El total de las nueve presas al 22 de diciembre da 3,213.6 millones de m³ y 39.2%, como en el plan.

## Fase 3. Frontend

**Condición:** capturas revisadas a 360, 768 y 1440 px, sin errores en consola, y se usa con teclado. **Cumple.**

| Tarea | Agente | Archivos |
| --- | --- | --- |
| Imagen nocturna de Sonora, ríos, logo y tema | `frontend` | `web/escena/`, `web/marca/`, `web/compartido/`, `web/vendor/` |
| Mapa, lista, expediente, ciudad y línea del tiempo | `frontend` | `web/` |
| Método y página de error 404 | `frontend` | `web/metodo/`, `web/404.html`, `web/lectura.css` |
| Lecturas por año en el núcleo y la API | `codigo` | `nucleo/`, `servidor/` |
| Pruebas en navegador real | `frontend` | `pruebas/test_web.py`, `pruebas/test_web_lecturas.py` |
| Capturas, teclado, estados y Lighthouse | Orquestador | Este documento |

**Evidencia** (Microsoft Edge real, con los datos del 24 de diciembre)

| Comprobación | Resultado |
| --- | --- |
| Capturas a 360, 768 y 1440 px, miradas una por una | Portada, cuenca, expediente, ciudad, línea del tiempo, Método, Reporte y 404: sin desborde ni texto cortado, consola limpia |
| Cada número de la página contra la API, con un programa aparte | 339 comprobaciones a 1440 px y 339 a 360 px, 0 diferencias |
| Solo con teclado, a 1440 y 360 px | 36 y 42 paradas con el foco siempre visible; el expediente abre con Enter y cierra con Escape, y el foco regresa; las gráficas y la línea del tiempo se mueven con flechas |
| Estados | Cargando, sin datos, error del servidor, sin conexión, falla a medias en un expediente, dato viejo amarillo y rojo, y navegador sin WebGL. "Reintentar" recupera la página |
| Lighthouse en celular | Portada: 97, 99, 99, 99 y 99 en cinco mediciones con el equipo quieto (con otras cosas corriendo bajó hasta 83). Método 99 a 100, Reporte 100. Accesibilidad y buenas prácticas, 100 siempre. La meta es 90 |
| Mapa en reposo | 0% de procesador: solo dibuja cuando algo se mueve |
| `pytest pruebas/test_web.py pruebas/test_web_lecturas.py` | Todas pasan; el total va en la Fase 6 |

**Correcciones en la revisión**

- La portada decía primero el porcentaje; ahora dice primero el volumen, como pide el proyecto.
- A 360 px la barra de secciones se salía de la pantalla. En la lista, las barras no medían lo mismo en todos los renglones, y ahí el largo es el dato.
- La tabla por año elegía las lecturas en el navegador. Ahora las entrega `nucleo/` (D29).
- La portada daba 78 en Lighthouse. Tres causas medidas: el texto empujaba la página al llegar, el navegador tardaba en preparar su formateador de números y el vidrio esmerilado era caro de pintar. En celular ese vidrio va sobre un fondo liso y no se notaba, así que se quitó ahí.

## Fase 4. Proyección y simulador

**Condición:** el rango de 80% acierta entre 75 y 85%; la presa que no cumple no muestra proyección. **Cumple.**

| Tarea | Agente | Archivos |
| --- | --- | --- |
| Método, prueba con el pasado y "si se repite un año" | `codigo` | `nucleo/`, `servidor/` |
| Contraste en Python | `codigo` | `pruebas/test_proyeccion_vs_python.py` |
| Sección en la ficha de presa | `frontend` | `web/` |
| Revisión y cierre | Orquestador | `docs/METODO.md` y este documento |

**Evidencia del cálculo**

| Comprobación | Resultado |
| --- | --- |
| `cargo test` | 35 pasan: 26 del núcleo y 9 de la API |
| `pytest pruebas/test_proyeccion_vs_python.py` | Pasa: todas las fechas de las diez presas, con margen de 0.000001 |
| Contraste del orquestador, con otro programa escrito antes que el de Rust | 80 comparaciones. Dos difieren en un caso de 882, un valor justo en el borde del rango; ninguna cambia qué se publica |
| "Si se repite un año" en WebAssembly contra una cuenta aparte | 18,550 puntos de las diez presas y todos los años, 0 diferencias |
| Prueba de que no usa el futuro | Cambiar cualquier lectura posterior a una fecha no cambia nada de lo calculado para ella |

Muestran proyección Oviáchic, El Novillo, El Molinito y Santa Teresa. No la muestran Mocúzari (acertó 85.5% a 4 semanas), La Angostura (74.5% a 12), Abelardo L. Rodríguez (69.8% a 12), Punta de Agua (el plan pide no publicarla), Bicentenario y Dique 10 (sin diez años de historia). La tabla completa está en `docs/METODO.md`. El método se escribió antes de ver resultados y no se movió.

**En la página**

| Comprobación | Resultado |
| --- | --- |
| Lo que se lee en pantalla contra la API y contra una cuenta aparte, en las diez presas | 1,304 comprobaciones, 0 diferencias: rangos, pruebas, motivos, 228 años que se repiten completos y 54 que se detienen antes |
| La presa que no cumple | Dice que no da un rango, por qué, y cómo le fue en la prueba |
| Celular y teclado | Todos los años se recorren con flechas a 360 y a 1440 px, consola limpia |

**Corrección de método en la revisión (D32).** El simulador abría en el año que dejaba la presa más vacía y anunciaba "0.0 millones de m³" para El Novillo. Pasaba porque ese año empezó con mucha más agua que hoy y bajó más puntos de los que la presa tiene ahora. Ahora la cuenta se detiene al llegar a cero o a la capacidad máxima y la página lo explica; abre en el último año completo y los atajos solo ofrecen años que sí se pueden repetir.

## Fase 5. Avisos y reporte

**Condición:** una alerta simulada sale una sola vez y el PDF se genera con un comando. **Cumple.**

| Tarea | Agente | Archivos |
| --- | --- | --- |
| Alertas, canales y modo simulado | `codigo` | `avisos/`, `.env.example` |
| Reporte de dos páginas | `codigo` | `avisos/reporte.py`, `avisos/fuentes/` |
| Rutas `/api/reporte` y `/reportes/` | `codigo` | `servidor/` |
| Pantalla Reporte | `frontend` | `web/reporte/`, `pruebas/test_web_lecturas.py` |
| Revisión y cierre | Orquestador | Este documento |

**Evidencia**

| Comprobación | Resultado |
| --- | --- |
| Cuatro corridas de `python -m avisos` con un estado previo cambiado a mano | Dos alertas en la segunda corrida, ninguna en la tercera ni en la cuarta |
| `python -m avisos reporte` | Código 0; dos páginas exactas, 51 kB; se revisaron las dos a la vista |
| `pytest pruebas/test_avisos.py` | Pasa, con Telegram y correo de prueba. **No se envió ningún mensaje real** |
| Pantalla Reporte a 360, 768 y 1440 px | Sin desborde y con la consola limpia. Las dos páginas se ven y se abren completas con teclado; Escape cierra y el foco regresa; descarga `batuc-2026-12-24.pdf` |
| Sus estados | Sin reporte dice cómo hacerlo; si falla, ofrece reintentar; si tiene más de 10 días, lo avisa |
| Lighthouse en celular | 100 en rendimiento, accesibilidad y buenas prácticas |

## Fase 6. Preparar la publicación

**Condición:** todo arranca desde cero siguiendo el README. **Cumple.**

| Pieza | Estado |
| --- | --- |
| Los tres pasos de Docker del README | Comprobados con la versión final: la página abre y dice que no hay datos; tras la ingesta y el reporte, todo contesta y el contenedor queda sano, sin privilegios. La imagen pesa 528 MB; construirla sin nada guardado tarda unos 4 minutos |
| Actualización con datos nuevos | Comprobada sin querer: esa noche Conagua ya había publicado el 25 de diciembre y BATUC lo tomó. 1,642 comprobaciones de la página contra la API y contra una cuenta aparte, 0 diferencias |
| Respaldo y restauración | Listos, con 9 pruebas |
| Originales comprimidos | Listos: el SIH pasa de 9 a 1.7 MB por día |
| README y guion de la demo | Escritos y comprobados contra la página |
| Pruebas en GitHub | Escritas; nunca se han ejecutado |

**Corrida desde cero.** En una copia con solo lo que entraría a Git (sin entorno, sin datos y sin compilar), los pasos del README tal cual:

| Paso | Resultado |
| --- | --- |
| Entorno de Python y dependencias | Código 0, 107 s |
| `python -m ingesta` | Primera vez: 35,204 lecturas, porque GitHub contestó 503 al archivo del SINA. Segunda vez: 49,616, sin duplicados. Ahora la ingesta avisa al final si falta una fuente completa, y el README dice qué hacer |
| `cargo run --release -p servidor` | Compila en 116 s y sirve la página |
| `python -m avisos reporte` | Código 0; dos páginas, revisadas a la vista |
| `python -m avisos`, dos veces | Código 0; la primera toma nota de los niveles, ningún mensaje repetido ni real |
| `python -m ingesta.respaldo` | Código 0, copia comprobada |
| `cargo fmt --check`, `cargo clippy`, `cargo test` | Sin avisos; 35 pasan (26 y 9) |
| `ruff check`, `ruff format --check`, `pytest` | Sin avisos; 154 pasan, ninguna omitida |

Después se borró la base del proyecto y se repitió ahí mismo: 49,616 lecturas de una vez, reporte y alertas con código 0, y otra vez 35 y 154 pruebas.

## Límites conocidos

- **Abrir directo la ficha de una presa en celular** (`/#presa=PECSO`) dio 70 en Lighthouse en la única medición: dibuja cuatro gráficas y 35 años de una vez. La portada, que es por donde entra la gente, cumple.
- **Bicentenario solo se actualiza con el boletín.** Si pasan más de 7 días sin uno nuevo, sale del total estatal y la página lo dice. Por eso el total pasó de 3,225 a 3,191 millones de m³ y de 37.6 a 38.9% del 24 al 25 de diciembre: entre esas dos cifras cambió también qué presas se suman.
- **El río Mátape no se ve encendido en el mapa.** OpenStreetMap no lo entregó (406) y no se insistió.
- **En pantallas chicas no caben los diez rótulos** del mapa; la lista siempre trae las diez presas.
- **Solo se probó en Microsoft Edge**, sin lector de pantalla real ni celular físico.

## Pendiente del autor

- **Fase 0.** Ver que la fuente funcione cinco días seguidos.
- **Fase 0.** Pedir a Conagua que confirme que se puede consultar el SIH con un programa una vez al día. Su cortafuegos acepta a la ingesta y rechaza a `curl`; mientras no haya permiso por escrito, puede cerrarse sin aviso.
- **Fase 1.** Programar la tarea diaria.
- **Fase 3.** Mostrar la página a cinco personas ajenas al proyecto.
- **Fase 3.** Pedir a alguien que conozca del agua que lea el glosario de Método. Las definiciones de cuenca, distrito de riego, obra de toma y evaporación se redactaron aquí, no vienen de un documento oficial.
- **Fase 5.** Crear el bot de Telegram o el correo y poner sus claves en `.env`. El envío real no se ha probado.
- **Fase 6.** Dominio, servidor y publicación.
- **Licencias.** SunCity no trae archivo de licencia: su equipo debe confirmarla por escrito. También falta elegir la licencia de BATUC.
- **Del plan.** Elegir la primera dependencia para el piloto y aclarar el dato de Hermosillo (35% según Agua de Hermosillo, 25% según la Comisión Estatal del Agua).
