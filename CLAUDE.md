# BATUC
Tablero de las presas de Sonora. El plan completo está en docs/PLAN.md.

## Cómo trabajas
1. Eres el orquestador. Delega: `Explore` busca, `codigo` programa Python y Rust, `frontend` hace web/.
2. Dos agentes no editan los mismos archivos al mismo tiempo.
3. Revisa cada cambio y corre las pruebas tú mismo antes de darlo por bueno.
4. Lleva docs/AVANCE.md al día: qué cerró, con qué prueba, qué sigue y qué falta del autor.
5. No crees ramas ni hagas commit o push. El autor lo hace al final.

## Reglas
- Ningún dato inventado. Si falta, se muestra que falta.
- Volumen primero; el porcentaje dice con qué capacidad se calculó.
- Los cálculos viven solo en nucleo/.
- Toda decisión de método se anota en docs/DECISIONES.md antes de programarla.
- Código limpio y con las menos líneas posibles sin perder claridad.
- Sin emojis. Textos para alguien que no sabe del tema.
- Sin llaves ni contraseñas en el repo.
- Si un sitio bloquea la descarga, no lo evadas: regístralo y usa el respaldo.
- No escribas nombres reales de personas del equipo en código, documentos, metadatos ni páginas. Usa "el autor".
- Los mensajes de commit que propongas no llevan "Co-Authored-By" ni firma de herramientas.
