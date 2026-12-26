# Decisiones

Cada una se anotó antes de programarla, con su razón y lo que cuesta si resulta equivocada. "hm³" es un millón de metros cúbicos.

## Datos (Fases 0 y 1)

**D1. Fuente elegida y respaldo** (revisada el mismo 25 de diciembre a las 13:55, cuando el SIH abrió). El nivel de hoy sale del SIH de Conagua, que da una lectura diaria. Los respaldos son los datos de Conagua que publica Sinagua y el boletín del Organismo de Cuenca Noroeste, que además es la única fuente de Bicentenario. Se descargan los tres y gana la lectura más reciente de cada presa. Al SIH se le pide primero un archivo: si contesta 403 o algo que no es un CSV, se anota y se sigue con los respaldos, sin insistir ni cambiar de identificación. *Por qué:* el SIH rechaza unos programas y acepta otros (ver DATOS.md); puede volver a cerrarse cualquier día. *Costo si está mal:* la lectura llega semanal y no diaria.

**D2. Si dos fuentes traen la misma presa y la misma fecha,** se usa la primera de esta lista: boletín, SIH, Sonora, SINA, Sinagua con volumen, Sinagua reconstruido. Todas se guardan. *Por qué:* donde Sonora y el SINA difieren, Sonora es continua y el SINA salta (ver DATOS.md).

**D3. Una sola capacidad por presa.** El porcentaje es volumen entre la capacidad ordinaria (NAMO) del catálogo del SINA. Bicentenario no está ahí y usa la del boletín: 392.6 hm³. *Por qué:* el SINA cambió varias veces la capacidad de Mocúzari y El Molinito y eso mueve el porcentaje sin que cambie el agua.

**D4. Volumen a partir de Sinagua.** Solo se usa donde faltan las demás. La última lectura viene redondeada dos veces (volumen y porcentaje, un decimal cada uno): se usa el centro del intervalo que cumple ambos. Las semanas anteriores solo traen porcentaje: el volumen es porcentaje por capacidad y se marca como reconstruido. *Costo:* hasta 0.05% de la capacidad, y la fecha puede estar corrida hasta 3 días, porque Sinagua pone la del miércoles a la lectura más cercana.

**D5. Valor imposible.** Negativo o mayor a la capacidad máxima (NAME) más 5%: se aparta en su propia tabla con el motivo y no entra a la serie.

**D6. Salto raro.** Se marca como dudosa la lectura que cambia más de 20 puntos de capacidad respecto a la anterior y la siguiente regresa otros 20, o que todavía no tiene siguiente que la confirme. Se ve con su marca y se sigue usando: son cuatro desde 1991 y las medianas casi no cambian. *Por qué:* las presas chicas sí suben así con una tormenta; borrar sería perder crecidas reales.

**D7. Cotejo.** Si dos fuentes difieren más de 1% de la capacidad en la misma presa y fecha, se anota.

**D8. Semanal antes, diaria después.** De Sonora se guarda en la base solo el miércoles, como el SINA; el archivo original queda completo. El SIH entra con todos sus días a partir de donde termina Sonora (19 de septiembre de 2024; Dique 10, agosto de 2014), y solo si coincide con las demás fuentes en las fechas comunes (la mediana de las diferencias debe ser menor a 0.5% de la capacidad). Los cálculos que necesitan semanas parejas usan los miércoles. *Por qué:* 35 años diarios no cambian las comparaciones y harían pesada la página; los últimos días sí importan.

**D9. Lo que no cambia se baja una vez.** El histórico del SINA, los libros de Sonora y los boletines viejos solo se descargan si no están guardados.

**D10. Qué presas entran.** Las nueve del plan más Bicentenario. Abraham González queda fuera porque está en Chihuahua. Dique 10 se cuenta en la cuenca del Yaqui porque se llena con el canal que sale de Oviáchic.

## Cálculos (Fase 2)

**D11. Lo normal.** Por cada año anterior desde 1991 se toma la lectura más cercana al mismo día y mes, a no más de 7 días. Con esos valores se saca la mediana y los percentiles 10, 25, 75 y 90 (interpolación lineal). El año en curso no cuenta. Hacen falta al menos 5 años; si no, se dice que faltan. *Por qué:* así se reproduce la tabla del plan.

**D12. Cómo se dice.** Entre los percentiles 25 y 75: "dentro de lo normal". Entre 10 y 25, o 75 y 90: "por debajo" o "por encima". Más allá: "muy por debajo" o "muy por encima". Siempre junto al nivel, porque normal no quiere decir bien.

**D13. Cambios.** Se comparan contra la lectura más cercana a 7 días antes (hasta 3 días de diferencia), 30 días antes (hasta 7) y el mismo día del año anterior (hasta 7). Si no hay, no se muestra. La respuesta dice qué fecha se usó.

**D14. Totales por cuenca y estado.** Suman la última lectura de cada presa si no es más de 7 días anterior a la más reciente del grupo; se dice qué presas entraron y cuáles no. La comparación con lo normal usa solo presas con lectura en esa fecha en al menos 20 años, las mismas en todos los años; por eso la del estado empieza en 1993, con El Molinito. *Por qué:* si en la suma entran presas nuevas, el total cambia sin que llueva.

**D15. Frescura.** Días entre la lectura y hoy, en hora de Hermosillo (UTC-7 todo el año). Más de 3: aviso amarillo. Más de 7: aviso rojo.

## Construcción

**D16. WebAssembly sin herramientas extra.** El núcleo se compila con `cargo` y se llama desde JavaScript con números sueltos y arreglos, sin `wasm-bindgen`. *Por qué:* son dos funciones y ahorra un programa que instalar.

**D17. Rust para WebAssembly dentro de la carpeta.** El destino `wasm32-unknown-unknown` no estaba instalado. Se bajó una copia de Rust en `.herramientas/` (fuera de Git) en vez de cambiar la del sistema.

**D18. Qué va en `nucleo/` y qué no.** Todo número que ve la gente sale de `nucleo/`: el PDF y las alertas se los piden al servidor. Las reglas de limpieza (D4 a D7) viven en `ingesta/`, porque deciden si una lectura entra y cómo se marca. Las pruebas en Python repiten las cuentas a propósito, para contrastarlas.

## Proyección y simulador (Fase 4)

Escritas el 25 de diciembre de 2026 a las 13:40, antes de programar el método y de ver sus resultados. Si el resultado sale mal, no se cambian: se publica que esa presa no tiene proyección.

**D19. El centro.** Para una fecha y un plazo (28 u 84 días), de cada año anterior desde 1991 se toma el cambio en puntos que hubo entre el mismo día y ese plazo después. Se suma al nivel de la fecha y se corta entre 0 y la capacidad máxima. El centro es la mediana. Hacen falta al menos 10 años. *Por qué:* es el método del plan.

**D20. El rango de 80%.** Parte de los percentiles 10 y 90 de esos mismos valores. Como el plan ya vio que así se queda corto (64% en Oviáchic), cada lado se estira por un factor que sale de los errores que el propio método tuvo **antes** de esa fecha: para cada semana anterior cuyo resultado ya se conocía, se mide cuántas veces habría que estirar el lado del rango para alcanzar lo que pasó, y se toma el percentil 80 de esas veces. Cada lado mide al menos 0.5 puntos para no dividir entre cero. El factor puede ser menor que 1. *Por qué:* corrige el rango sin mirar el futuro y sin escoger un número a mano.

**D21. La prueba.** Cada lectura de miércoles desde enero de 2010 cuyo resultado ya se conoce. En cada una se usan solo lecturas de esa fecha o anteriores, también para el factor de D20. Se mide el error medio del centro, el error medio de "se queda igual que hoy" y cuántas veces lo que pasó cayó dentro del rango.

**D22. Cuándo se publica.** Una presa muestra proyección solo si cumple todo, en los dos plazos: el rango acertó entre 75 y 85% de las veces, el error medio es menor que el de "se queda igual", y el error medio a 12 semanas no pasa de 15 puntos. Si falla algo, no se muestra ninguna de las dos y se dice por qué, con sus números. *Por qué 15:* con más error no se distingue una presa a la mitad de una a dos tercios.

**D22b. Punta de Agua queda fuera** (anotada a las 13:54, después de un cálculo previo del orquestador; el resto de esta sección no cambió). El plan pide no publicar ahí por su error de 20.6 puntos. Ese número salía de niveles negativos; al cortar en cero (D19) el error baja a 14.8 y la presa pasaría la regla por poco. Se respeta lo que el plan pide: no se muestra. Para mostrarla basta quitarla de la lista en `servidor/`.

**D23. Si se repite un año.** Se toman los cambios semana a semana que hubo a partir del mismo día del año elegido, hasta 52 semanas, y se suman al nivel de hoy, cortando entre 0 y la capacidad máxima. Donde a ese año le falte una lectura, falta el punto. Es un supuesto, no un pronóstico, y así se dice.

## Avisos y reporte (Fase 5)

**D24. Qué dispara una alerta.** Dos cosas: que una presa cruce un nivel (10, 25, 50, 75, 90 o 100% de su capacidad, de subida o de bajada) o que en una semana cambie más rápido de lo que acostumbra. "Lo que acostumbra" es el percentil 95 de sus propios cambios semanales desde 1991, y al menos 2 puntos. *Por qué:* un número fijo avisaría cada semana por Dique 10, que sube y baja a diario, y nunca por El Novillo.

**D25. Una sola vez.** Un nivel cuenta como cruzado cuando se pasa por 1 punto o más; así una presa que ronda 25% no avisa cada semana. El cambio rápido avisa a lo mucho una vez cada 7 días por presa y sentido: con lecturas diarias, el mismo desplome se vería en siete lecturas seguidas. Lo ya avisado se guarda en `datos/avisos.db`, aparte de la base de lecturas, para que rehacer la base no repita mensajes. La primera corrida solo toma nota del nivel de cada presa y no avisa cruces. *Costo:* un cruce ocurrido justo antes de la primera corrida no se avisa.

**D26. Con qué lecturas no se avisa.** Dudosas (hasta que se confirmen) y las de más de 7 días.

**D27. Modo simulado.** Sin claves en `.env`, el mensaje se escribe en `datos/avisos/` y en pantalla, y queda marcado como simulado. Con claves de Telegram o de correo se envía por ahí. Si un envío real falla, no se marca y se reintenta en la siguiente corrida.

**D28. El reporte.** Dos páginas en PDF con los números de la API, fechado con la última lectura. Junto al PDF se guarda una imagen de cada página para la vista previa: los celulares no muestran un PDF dentro de una página.

## Página (Fases 3 y 4)

**D29. La tabla por año.** El expediente enseña cómo estaba la presa en esta fecha cada año, desde 1991. La lectura de cada año la elige `nucleo/` con la misma regla de D11 y la entrega la API; la página solo la escribe. Si a un año le falta, dice "sin dato".

**D30. La línea del tiempo.** Va de miércoles en miércoles desde enero de 1991. En cada fecha se ve la última lectura hasta ese día, si no tiene más de 7 días; si no la hay, la columna queda punteada y dice "sin dato". *Por qué 7:* es la misma tolerancia del resto del método, y alcanza: entre 1991 y hoy la historia es semanal casi sin fallas (de 23,892 intervalos entre lecturas, solo 18 pasan de 7 días). Lo típico se calcula solo con años anteriores a la fecha que se está viendo. Mover el tiempo cierra la ficha que esté abierta: una ficha de hoy junto a un mapa de 2005 daría dos cifras distintas de la misma presa.

**D31. El simulador en la página.** `repetir` devuelve volumen y porcentaje de cada semana, para que la página escriba el volumen primero sin hacer cuentas. Abre en el último año completo, que es el que la gente recuerda. Ofrece todos los años con lectura en esta fecha y dos atajos: el que dejaría la presa más llena y el que la dejaría más vacía al cabo de 52 semanas. *Por qué 52:* así entran completas la temporada de secas y la de lluvias.

**D32. Cuando un año no se puede repetir completo** (precisa D23). Si al sumar los cambios de ese año la cuenta baja de cero o pasa de la capacidad máxima, se detiene en esa semana: de ahí en adelante no hay número. La página lo explica con el nivel en que empezó ese año y no lo presenta como un pronóstico de presa vacía. Esos años no entran en los atajos. *Por qué:* a El Novillo le pasa con 5 de 35 años, porque empezaron con mucha más agua que hoy y bajaron más puntos de los que ahora tiene. Decir "0 millones de m³ en mayo" sería falso: después de tocar cero, las subidas siguientes partirían de un nivel negativo que nunca existió.
