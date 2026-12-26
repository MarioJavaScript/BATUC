# Cómo se calcula cada número

Para quien quiera revisar el método. Las razones de cada decisión están en [DECISIONES.md](DECISIONES.md) y el origen de los datos en [DATOS.md](DATOS.md). Todos los cálculos viven en `nucleo/` y se comprueban contra otro programa, escrito aparte en Python (`pruebas/`).

## Volumen y porcentaje

El dato principal es el **volumen** de agua guardada, en millones de metros cúbicos.

El **porcentaje** es ese volumen entre la **capacidad ordinaria** de la presa (NAMO, el nivel hasta donde se llena en operación normal). Cada presa tiene una sola capacidad en BATUC, la del catálogo del SINA, y se usa para todos los años.

Una presa puede pasar de 100%: por encima de la capacidad ordinaria hay un espacio extra para crecidas. Oviáchic, por ejemplo, tiene 3,023.1 de capacidad ordinaria y 4,478.2 de máxima.

**Por qué puede no coincidir con la prensa.** El 19 de noviembre de 2026 un reporte puso a El Novillo en 1,358.4 millones de m³ y 45%. Con la capacidad ordinaria del catálogo (2,833.07), ese mismo volumen es 48%. El agua es la misma; cambia contra qué se compara.

## Qué es lo normal

Para una fecha se toma, de cada año anterior desde 1991, la lectura más cercana al mismo día y mes, a no más de siete días. Con esos valores se calcula:

- la **mediana**: la mitad de los años tuvo más y la mitad tuvo menos;
- la **zona normal**: entre los percentiles 25 y 75, donde cayó la mitad de los años;
- cuántos años tuvieron menos agua que hoy.

El año en curso no se incluye. Con menos de cinco años no se compara: es el caso de Bicentenario.

**Normal no quiere decir bien.** La Abelardo L. Rodríguez está casi vacía y eso es lo típico desde 1991.

## Cambios

El nivel de hoy contra la lectura más cercana a 7 días antes (hasta 3 días de diferencia), a 30 días antes y al mismo día del año anterior (hasta 7). Se dice qué fecha se usó.

## Totales

El total de una cuenca suma la última lectura de cada presa, si no es más de siete días anterior a la más reciente del grupo. La comparación con lo normal solo usa presas con 20 años o más de historia, siempre las mismas: si entraran presas nuevas, el total subiría sin que lloviera.

## Edad de la lectura

Más de 3 días: aviso amarillo. Más de 7: aviso rojo.

## Proyección a 4 y 12 semanas

**La idea.** Si en estas mismas fechas de otros años la presa subió o bajó tantos puntos, ¿dónde quedaría si desde el nivel de hoy pasara lo mismo?

1. De cada año anterior desde 1991 se toma el cambio entre el mismo día y 4 (o 12) semanas después.
2. Cada cambio se suma al nivel de hoy. El resultado se corta en cero y en la capacidad máxima.
3. El centro es la mediana. El rango parte de los percentiles 10 y 90.
4. Ese rango acertaba menos de lo prometido, así que se estira. Cuánto, lo dicen los errores que el propio método tuvo **antes** de la fecha que se calcula: si en el pasado había que hacerlo 1.4 veces más ancho para atinarle 8 de cada 10 veces, hoy se hace 1.4 veces más ancho. Si sobraba, se angosta.

**La prueba.** Se repitió el ejercicio cada miércoles desde enero de 2010, usando solo lo que se sabía ese día, también para el factor. Son más de 870 fechas por presa.

Resultados con datos hasta el 24 de diciembre de 2026. Los errores van en puntos de la capacidad.

| Presa | Plazo | Fechas | Error medio | Si nada cambia | Acierto antes de estirar | Acierto del rango | ¿Se publica? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Oviáchic | 4 semanas | 882 | 3.7 | 5.2 | 62.7% | 84.1% | Sí |
| Oviáchic | 12 semanas | 874 | 9.2 | 13.5 | 59.6% | 84.4% | Sí |
| El Novillo | 4 semanas | 882 | 4.1 | 5.0 | 73.0% | 75.4% | Sí |
| El Novillo | 12 semanas | 874 | 8.7 | 11.4 | 76.5% | 75.6% | Sí |
| Mocúzari | 4 semanas | 882 | 3.3 | 7.2 | 76.6% | 85.5% | No |
| Mocúzari | 12 semanas | 874 | 7.8 | 19.7 | 75.2% | 84.1% | No |
| La Angostura | 4 semanas | 882 | 3.1 | 4.0 | 75.3% | 78.3% | No |
| La Angostura | 12 semanas | 874 | 7.7 | 9.9 | 73.1% | 74.5% | No |
| Abelardo L. Rodríguez | 4 semanas | 882 | 0.6 | 0.7 | 93.4% | 75.4% | No |
| Abelardo L. Rodríguez | 12 semanas | 874 | 1.5 | 1.5 | 91.4% | 69.8% | No |
| El Molinito | 4 semanas | 882 | 2.6 | 3.1 | 90.4% | 84.7% | Sí |
| El Molinito | 12 semanas | 874 | 5.9 | 7.3 | 88.6% | 83.4% | Sí |
| Santa Teresa | 4 semanas | 882 | 2.6 | 2.7 | 76.6% | 80.3% | Sí |
| Santa Teresa | 12 semanas | 874 | 5.6 | 6.6 | 82.5% | 83.6% | Sí |
| Punta de Agua | 4 semanas | 882 | 7.0 | 9.2 | 71.5% | 80.2% | No |
| Punta de Agua | 12 semanas | 874 | 14.8 | 24.5 | 71.7% | 78.5% | No |

Por qué no se publican:

- **Mocúzari:** a 4 semanas el rango acertó 85.5%, medio punto más de lo permitido. Quiere decir que salió un poco más ancho de lo necesario.
- **La Angostura:** a 12 semanas acertó 74.5%, medio punto menos.
- **Abelardo L. Rodríguez:** a 12 semanas acertó 69.8%. Está casi vacía y no hay cambio que proyectar.
- **Punta de Agua:** pasa la regla por poco, pero el plan pide no publicarla: es una presa chica y su error a 12 semanas es de 14.8 puntos.
- **Bicentenario y Dique 10:** no tienen diez años de historia.

Mocúzari y La Angostura quedaron fuera por décimas. No se movió la regla para que entraran. La prueba se repite sola cada vez que llegan lecturas, así que una presa puede entrar o salir.

**Regla para publicar**, fijada antes de ver resultados: en los dos plazos, el rango debe acertar entre 75 y 85% de las veces y el error medio debe ser menor que suponer que nada cambia; a 12 semanas, además, no puede pasar de 15 puntos. La presa que falla en algo no muestra proyección.

**Diferencias con la prueba inicial del plan.** Los errores de El Novillo, Oviáchic y La Angostura son los mismos, a una décima. Mocúzari mejora porque aquí se usa una sola capacidad; el SINA la cambió entre 950 y 1,200. Punta de Agua baja de 20.6 a 14.8 puntos porque aquí el nivel no puede ser negativo; aun así no se publica, porque el plan lo pide.

## Si se repite un año

Se toman los cambios semana a semana que siguieron al mismo día del año elegido y se suman al nivel de hoy. Es un supuesto para explorar, no un pronóstico. El cálculo corre en el navegador con el mismo núcleo del servidor.

Si la cuenta baja de cero o pasa de la capacidad máxima, se detiene en esa semana. Suele pasar con años que empezaron mucho más llenos que hoy: bajaron más puntos de los que la presa tiene ahora. No quiere decir que la presa se vaciaría, sino que ese año no se puede repetir desde el nivel de hoy.

## Línea del tiempo

Va de semana en semana desde enero de 1991. En cada fecha se ve la última lectura de cada presa hasta ese día, si no tiene más de siete días; si no la hay, dice "sin dato". Lo típico de esa fecha se calcula solo con los años anteriores a ella y pide al menos cinco, así que aparece desde 1996.

## Lo que este método no puede decir

- No sabe de lluvia por venir ni de decisiones de operación. Solo supone que el futuro se parece a algún año pasado.
- No predice cortes ni tandeos, no opina sobre la seguridad de las presas y no dice cuántos días de agua quedan.
- 35 años son pocos para los extremos: un año como nunca antes queda fuera del rango.
- Las fechas de la prueba van de semana en semana y se enciman: una misma sequía aparece en muchas. Más de 870 fechas no equivalen a 870 casos distintos.

## Cómo repetir las cuentas

```
python -m ingesta
cargo test
cargo build --release
pytest
```

`pruebas/test_nucleo_vs_python.py` y `pruebas/test_proyeccion_vs_python.py` rehacen los números con pandas, sin compartir código con `nucleo/`, y exigen que coincidan.
