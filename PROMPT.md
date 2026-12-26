Construye BATUC completo, de la Fase 0 a la 6, sin intervención humana.

Lee primero CLAUDE.md y docs/PLAN.md completos. Si existe docs/AVANCE.md, léelo y continúa desde donde quedó.

## Autonomía

- No me hagas preguntas ni esperes mi visto bueno. Al cerrar una fase, empieza la siguiente.
- Si algo es ambiguo, elige la opción más simple que respete el plan y anótala con su razón en docs/DECISIONES.md.
- Si algo falla, busca la causa e intenta hasta tres soluciones distintas. Si sigue fallando, anótalo en docs/AVANCE.md y avanza con todo lo que no dependa de eso.
- Lo que necesite personas, cuentas, claves, pagos o días de espera va a "Pendiente del autor" en docs/AVANCE.md. No lo simules como hecho.
- Trabaja solo dentro de esta carpeta. No publiques, no envíes mensajes reales y no contrates nada.
- No uses git commit, push ni ramas. Si un permiso te bloquea algo, no busques cómo rodearlo.

## Preparación

1. Comprueba que existan Rust, Python 3, Node y git. No instales programas del sistema: si falta uno, anótalo y avanza con lo demás.
2. Usa un entorno .venv para Python y dependencias con versión fija.
3. Clona en referencias/ solo para consulta:
   - https://github.com/elproshaitron-stack/SunCity (base visual, código propio)
   - https://github.com/Exmachia/Sinagua (historia de presas, código MIT)
4. Copia de SunCity a web/ solo lo que se use. Conserva los créditos y licencias de ambos.

## Ciclo de cada fase

1. `Explore` revisa qué existe.
2. Escribe en docs/AVANCE.md las tareas de la fase, con agente y archivos.
3. `codigo` y `frontend` implementan. En paralelo solo si no comparten archivos.
4. Revisa los cambios y corre: cargo fmt --check, cargo clippy -- -D warnings, cargo test, ruff check y pytest, según lo que ya exista.
5. Comprueba la condición de cierre de la fase en docs/PLAN.md y guarda la evidencia: comando y resultado real.
6. Si no cumple, corrige y repite. Si cumple, márcala cerrada y sigue.

## Detalles que no puedes pasar por alto

- Fase 0: prueba https://sih.conagua.gob.mx/basedatos/Presas/0_Catalogo_de_presas.csv y un CSV por clave en la misma ruta: AOBSO, PECSO, ARCSO, LCDSO, ARLSO, PMOSO, CHTSO, AGCSO e IRASO. Máximo una petición por segundo. Anota columnas, unidades, fechas, huecos y si trae extracciones, evaporación o lluvia. Busca también la serie de la presa Bicentenario (Los Pilares) y el conjunto de presas de datos.sonora.gob.mx.
- Fase 2: compara contra la tabla de presas del plan, que es del 23 de diciembre de 2026. Si difiere, explica por qué.
- Fase 3: abre la página en un navegador real, toma capturas a 360, 768 y 1440 px y míralas. Corrige texto cortado, encimado o ilegible. Revisa los estados cargando, vacío, error y dato viejo.
- Fase 4: en cada fecha de la prueba usa solo datos anteriores a ella. No ajustes el método para que el resultado se vea bien.
- Fase 5: las alertas corren en modo simulado mientras no haya claves en .env. Incluye un .env.example sin valores reales.

## Terminaste cuando

1. Las fases 0 a 6 están cerradas, o dicen con claridad qué las bloqueó.
2. Borras la base, repites los pasos del README desde cero y todo funciona.
3. Todas las pruebas pasan en esa última corrida.

Entrégame al final un resumen corto: qué funciona, qué no, resultado real de las pruebas, pendientes míos, cómo abrirlo y los comandos de git para subirlo yo.
