# De dónde salen los datos

Comprobado el 25 de diciembre de 2026, entre las 13:13 y las 13:51 (hora de Hermosillo), con un cliente que se identifica como `BATUC/0.1 (tablero independiente de presas)` y nunca más de una petición por segundo.

## Qué funciona hoy

| Fuente | ¿Responde? | Qué trae | Primera y última fecha | Papel en BATUC |
| --- | --- | --- | --- | --- |
| SIH de Conagua, un CSV por presa | **Sí, pero no a todos los programas** | Una lectura diaria de nueve presas, con extracción, lluvia y evaporación | Volumen desde 1 ene 1993 a 24 dic 2026 | **Fuente elegida** para el nivel de hoy |
| Repositorio de Sinagua (datos de Conagua) | Sí | Una lectura por semana de nueve presas | 2 ene 1991 a 23 dic 2026 | **Respaldo** si el SIH se cierra |
| Boletín del Organismo de Cuenca Noroeste (Conagua) | Sí | Diez presas, extracción, lluvia y evaporación del día | Última edición: 17 dic 2026 | Cotejo, segundo respaldo y única fuente de Bicentenario |
| Datos abiertos de Sonora | Sí, menos un archivo | Volumen diario de diez presas | 1 jul 1941 a 19 sep 2024 | Historia |
| SINA, histórico semanal (copia en Sinagua) | Sí | Volumen semanal de nueve presas | 2 ene 1991 a 23 abr 2025 | Historia donde Sonora no llega |

## Evidencia

### SIH de Conagua: abre para unos programas y para otros no

| Hora | Programa | Archivo | Respuesta |
| --- | --- | --- | --- |
| 13:14 y 13:15 | `curl` | `0_Catalogo_de_presas.csv` | 302 y luego **403**: "Request unsuccessful. Incapsula incident ID: 188000460093825400-170106375953451954" |
| 13:16:18 a 13:16:32 | `curl` | Los nueve CSV por clave, uno por uno | **403** en los nueve |
| 13:46:41 a 13:46:50 | La ingesta de BATUC (`httpx`) | El catálogo y los nueve CSV | **200**, 25 kB y entre 177 kB y 1.3 MB cada uno |
| 13:47 y 13:49 | La ingesta de BATUC | Los mismos | **200**, sin cambios |
| 13:50:38 | `curl` | El catálogo | **403** |

El servidor tiene un cortafuegos (Incapsula) que decide según el programa que pregunta. La ingesta usa la misma identificación que `curl`, honesta, sin imitar a un navegador y sin cambiar de red: simplemente a ella sí la deja pasar. **Puede dejar de hacerlo cualquier día.** Si contesta 403, la ingesta lo anota, no insiste y usa los respaldos.

Lo que trae cada `{clave}.csv`:

- Una ficha de siete renglones, un encabezado y un renglón por día.
- Columnas: `Estacion`, `Fecha` (AAAA-MM-DD), `Nivel(m)`, `Precipitacion(mm)`, `VolumenAlm(Mm3)` en millones de m³, `ObraToma(m3/s)`, `Vertedor(m3/s)`, `Derrame(m3/s)`, `Evaporacion(mm)`. **El orden cambia de una presa a otra**: hay que buscarlas por nombre.
- **Sí trae extracción** (obra de toma), **lluvia y evaporación**. Desde 2020 tienen dato en 98 a 100% de los días.
- El nivel del agua llega hasta los años cuarenta y cincuenta; el volumen empieza en enero de 1993 (El Molinito y Punta de Agua, febrero de 1993; Dique 10, agosto de 2014).
- Huecos de volumen de más de una semana: ninguno en Oviáchic, El Novillo, Mocúzari, La Angostura y Abelardo L. Rodríguez; dos en El Molinito (1994); uno en Santa Teresa (1993); dos en Punta de Agua (1993 y 1994); uno en Dique 10, de agosto de 2014 a enero de 2018.
- Detalles sucios: Dique 10 tiene un renglón fechado en 1899 y un volumen imposible el 15 de julio de 2020.
- No hay archivo de Bicentenario ni aparece en el catálogo.

### Repositorio de Sinagua

- `public/data/presas.json`: 200, 69,345 bytes. Última lectura de cada presa, en millones de m³ y en porcentaje, los dos redondeados a un decimal.
- `public/data/presas/{clave}.json`: 200. Lista `[fecha, porcentaje]`, un dato cada miércoles.
- `data/fuentes/sina_presas.csv.gz`: 2.4 MB, 326,760 renglones de 212 presas. Columnas `clave, fecha, almac, namo, name`, en millones de m³.
- **La fecha puede estar corrida.** Sinagua pone la del miércoles a la lectura más cercana, hasta 3 días. Lo que publica como 23 de diciembre de 2026 es, en siete de nueve presas, la lectura del 22 según el SIH. La tabla del plan salió de ahí.
- Se actualiza lunes y jueves. La copia usada es la `2913318`, del 24 de diciembre de 2026.
- GitHub contestó 503 en tres de seis peticiones seguidas y 200 al repetirlas. La descarga reintenta con espera.
- Después del 23 de abril de 2025 solo publica porcentajes. El volumen de esas semanas se reconstruye y puede variar hasta 0.05% de la capacidad (1.5 millones de m³ en Oviáchic). Ver la decisión D4.

### Boletín del Organismo de Cuenca Noroeste

- Página: <https://www.gob.mx/conagua/acciones-y-programas/noroeste>, 200. Enlaza solo la edición más reciente: `Boletin_OCNO_-_17_Diciembre_2026.pdf` (200, 680,594 bytes).
- Es un PDF de una página con tabla de presas. Trae capacidad, elevación, almacenamiento de hoy, de ayer y de hace un año, entrada de agua, **extracción** (obra de toma, vertedor libre y controlado), **lluvia y evaporación** por estación.
- Las ediciones anteriores siguen en gob.mx, pero no hay un índice. Encontramos 13: 26 abr, 2 y 16 may 2024; 14 y 17 ene, 14 feb, 23 jul, 2 sep, 19 nov y 9 dic 2025; 14 ene, 20 abr y 17 dic 2026.
- Se leyeron las 13 y en todas cuadran las diez presas: el volumen entre la capacidad da el porcentaje impreso (Punta de Agua con 16.16, que el boletín imprime redondeada a 16.2).
- No incluye Dique 10: para esa presa el boletín no sirve de respaldo.

### Datos abiertos de Sonora

- Conjunto [Recursos Hídricos](https://datos.sonora.gob.mx/dataset/ee8f639f-5e89-46ae-93b9-934b05fc6233), de la Secretaría de Agricultura del estado, licencia CC-BY. Un libro de Excel por década: 1941-1949, 1950-1959, 1970-1979 y así hasta 2020-2024.
- Columnas `Clave`, `Fecha`, `Almacenamiento(hm³)`. Una lectura diaria, sin duplicados. El guion (`-`) significa sin dato.
- **El archivo de 1960-1969 da error 404 en el propio portal.** Esos diez años quedan como hueco.
- No trae extracción, lluvia ni evaporación.

## Qué tan confiables son

Se compararon las fuentes entre sí en las fechas que tienen en común:

| Comparación | Fechas en común | Coinciden (diferencia menor a 0.1% de la capacidad) |
| --- | --- | --- |
| Sonora y SINA, ocho presas | 1,650 a 1,759 por presa | 99.5 a 99.9%; El Novillo, 96.9% |
| Sonora y boletín, Bicentenario | 8 | Las 8 |
| SIH y boletín, ocho presas | 38 por presa | Las 38 en siete; Santa Teresa, 37 |
| SIH y Sonora, ocho presas | 11,336 a 11,585 por presa | 99.8 a 99.9% |
| Boletín del 17 dic y Sinagua, lectura del 16 dic | 8 presas | Las 8 |

Donde no coinciden encontramos tres errores de origen:

1. **El Novillo, 22 jul 2020 a 30 jun 2021.** El SINA reportó 199.49 millones de m³ de menos en 50 semanas: justo la capacidad muerta de la presa (el agua del fondo que no se puede sacar). La serie de Sonora sí es continua. Se usa la de Sonora.
2. **20 dic 2023.** El SINA trae un salto falso en todas las presas (Oviáchic pasa de 938 a 1,181 y regresa a 948 en dos semanas). Se usa Sonora.
3. **21 ago 2024.** Santa Teresa y Punta de Agua están intercambiadas entre las dos fuentes. La diferencia es menor a un millón de m³.

Además, el SINA cambió varias veces la capacidad con la que calcula sus porcentajes: Mocúzari aparece con 950, 1,040 y 1,200, y El Molinito con 28, 121 y 130 millones de m³. Por eso BATUC no usa porcentajes ajenos: toma el volumen y lo divide siempre entre la misma capacidad.

## Huecos desde 1991

Con las fuentes ya juntas, estos son los periodos de más de una semana sin lectura:

| Presa | Primera lectura | Huecos |
| --- | --- | --- |
| Oviáchic, El Novillo, Mocúzari, La Angostura, Santa Teresa | 2 ene 1991 | Ninguno |
| Abelardo L. Rodríguez | 2 ene 1991 | Una semana, en marzo de 1995: la lectura era imposible y se apartó |
| El Molinito | 3 feb 1993 | Ninguno |
| Punta de Agua | 2 ene 1991 | Abr 1992 a ene 1993, ago 1993, abr a sep 1994 |
| Dique 10 | 1 ago 2014 | Ago 2014 a ene 2018 |
| Bicentenario | 29 mar 2023 | Desde el 19 sep 2024 solo hay las fechas de los boletines encontrados; el hueco más largo es de abril a diciembre de 2026 |

Los huecos no se rellenan: se ven en la gráfica.

## Bicentenario (Los Pilares)

No está en el catálogo del SINA ni en Sinagua. Su serie se arma con dos fuentes oficiales: los datos abiertos de Sonora (27 mar 2023 a 19 sep 2024; en la base, desde el miércoles 29) y los boletines (cada uno trae tres fechas). Última lectura: 27.298 millones de m³ el 17 de diciembre de 2026, 7.0% de una capacidad de 392.6. Con tres años de datos todavía no se puede decir qué es lo normal para ella.

## Quién usa el agua

| Dato | Quién lo dice | Fecha |
| --- | --- | --- |
| Hermosillo: entre 60 y 65% viene de pozos y 35% del acueducto de El Novillo. El Molinito ya no aporta | Agua de Hermosillo, [Uniradio Informa](https://www.uniradioinforma.com/gobierno/hermosillo-contara-agua-suficiente-verano-asegura-organismo-operador-n893053) | 6 jul 2026 |
| Hermosillo: el acueducto aporta alrededor de 25% | Comisión Estatal del Agua, [El Imparcial](https://www.elimparcial.com/son/hermosillo/2026/08/03/aclara-cea-reduccion-momentanea-en-el-acueducto-independencia/) | 2 ago 2026 |
| El acueducto sacó 2,958,703 m³ de El Novillo en junio de 2026 y 41.25 millones de m³ en todo 2025 | Conagua, [reportes mensuales](https://www.gob.mx/conagua/acciones-y-programas/extracciones-por-obra-de-toma-del-acueducto-independencia) | jun 2026 y dic 2025 |
| Ciudad Obregón toma su agua de los canales de riego que salen de Oviáchic | Gobierno de Sonora, [Plan Hídrico 2023-2053](https://www.sonora.gob.mx/images/documentos/plan-hidrico-sonora-2023-2053.pdf), sección 6.3.1 | 2023 |
| La Angostura, El Novillo y Oviáchic forman el sistema de los distritos de riego 041 (Río Yaqui) y 018 (Colonias Yaquis) | Conagua, [boletín](https://www.gob.mx/cms/uploads/attachment/file/1121567/Boletin_OCNO_-_17_Diciembre_2026.pdf) y [comunicado 018-2022](https://www.gob.mx/cms/uploads/attachment/file/754391/OCNO_22082022.pdf) | 17 dic 2026 y 22 ago 2022 |
| Mocúzari riega el distrito 038 (Río Mayo) | Gobierno de Sonora, Plan Hídrico 2023-2053, sección 2.2.1.1 | 2023 |
| De Punta de Agua dependen La Misa, Punta de Agua y Palo Verde, en Guaymas | [El Imparcial](https://www.elimparcial.com/son/sonora/2025/05/05/cambia-la-sequia-la-vida-pobladores-cercanos-a-punta-de-agua-en-sonora/) | 5 may 2025 |
| Bicentenario se construyó sobre todo para controlar crecidas | Conagua, [comunicado 527-20](https://www.gob.mx/cms/uploads/attachment/file/561536/Comunicado_de_Prensa_527-20.pdf) | 2020 |

De Santa Teresa y Dique 10 solo encontramos su uso oficial (riego). No encontramos un documento que diga qué distrito o cuántos productores las usan, y así se muestra.

## Lo que no se revisó

El Monitor de Sequía y la lluvia del Servicio Meteorológico Nacional son de la versión 3 y el plan pide no avanzar en ella sin un aliado.

La presa Abraham González aparece en el boletín, pero está en Chihuahua: queda fuera.

## Créditos

- Datos de presas: Comisión Nacional del Agua (Conagua) y Gobierno del Estado de Sonora (CC-BY).
- Copia procesada de los datos de Conagua: [Sinagua](https://github.com/Exmachia/Sinagua), código MIT. Su licencia está en [licencias/SINAGUA.txt](licencias/SINAGUA.txt).
- Sistema visual: [SunCity](https://github.com/elproshaitron-stack/SunCity) 2.0.0. Ver [licencias/SUNCITY.md](licencias/SUNCITY.md).
