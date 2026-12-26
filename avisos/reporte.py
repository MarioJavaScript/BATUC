"""El reporte semanal (D28): dos páginas exactas con los números de la API."""

import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree

import pypdfium2
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from avisos import RAIZ, fecha, numero, volumen

ANCHO, ALTO = letter
MARGEN, PIE = 40, 48
DERECHA = ANCHO - MARGEN
LOGO = RAIZ / "web" / "marca" / "logo.svg"
TINTA, GRIS = HexColor("#0b1218"), HexColor("#5b6b74")
AGUA, FALTA = HexColor("#1f7fb8"), HexColor("#cf7a3c")
NORMAL, FUERTE, TITULO = "Archivo", "Archivo-SemiBold", "ArchivoExpanded-Light"
for _letra, _archivo in ((NORMAL, "Archivo-Regular"), (FUERTE, FUERTE), (TITULO, TITULO)):
    pdfmetrics.registerFont(TTFont(_letra, RAIZ / "avisos" / "fuentes" / f"{_archivo}.ttf"))


class NoCabe(Exception):
    pass


class Hoja:
    """Escribe de arriba abajo y falla si algo se sale, en vez de abrir otra página."""

    def __init__(self, lienzo, pagina):
        self.c, self.pagina, self.y = lienzo, pagina, ALTO - MARGEN

    def bajar(self, alto):
        self.y -= alto
        if self.y < PIE:
            raise NoCabe(f"El contenido de la página {self.pagina} del reporte no cabe.")

    def texto(self, x, texto, tam=9, letra=NORMAL, color=TINTA, ancho=None, derecha=False):
        """Una línea en la altura actual; con `derecha`, termina en `x`."""
        mide = pdfmetrics.stringWidth(texto, letra, tam)
        if mide > (ancho or (x - MARGEN if derecha else DERECHA - x)) + 0.1:
            raise NoCabe(f"No cabe en su lugar (página {self.pagina}): {texto}")
        self.c.setFont(letra, tam)
        self.c.setFillColor(color)
        (self.c.drawRightString if derecha else self.c.drawString)(x, self.y, texto)

    def parrafo(self, texto, tam=9, letra=NORMAL, color=TINTA, x=MARGEN):
        for linea in simpleSplit(texto, letra, tam, DERECHA - x):
            self.bajar(tam * 1.35)
            self.texto(x, linea, tam, letra, color)

    def raya(self, color=GRIS):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(0.5)
        self.c.line(MARGEN, self.y, DERECHA, self.y)

    def seccion(self, titulo):
        self.bajar(22)
        self.texto(MARGEN, titulo, 11.5, FUERTE)
        self.bajar(5)
        self.raya()

    def barra(self, x, ancho, porcentaje, tipico):
        """Agua, lo que falta (contorno) y la raya de lo típico."""
        self.c.setFillColor(AGUA)
        self.c.rect(x, self.y - 1, ancho * min(max(porcentaje, 0), 100) / 100, 8, stroke=0, fill=1)
        self.c.setStrokeColor(FALTA)
        self.c.setLineWidth(0.8)
        self.c.rect(x, self.y - 1, ancho, 8, stroke=1, fill=0)
        if tipico is not None:
            marca = x + ancho * min(tipico, 100) / 100
            self.c.setStrokeColor(TINTA)
            self.c.setLineWidth(1.6)
            self.c.line(marca, self.y - 4, marca, self.y + 10)

    def pie(self):
        self.y = 26
        self.texto(MARGEN, "BATUC, tablero independiente de las presas de Sonora", 7.5, color=GRIS)
        self.texto(DERECHA, f"Página {self.pagina} de 2", 7.5, color=GRIS, derecha=True)


def logo(lienzo, x, arriba, lado):
    """El trazo de web/marca/logo.svg (viewBox de 24), si ya existe; usa solo M, L, H, V, C y S."""
    if not LOGO.exists():
        return False
    d = ElementTree.parse(LOGO).find(".//{*}path").get("d")
    camino = lienzo.beginPath()
    px = py = 0
    control = None
    for orden, cuerpo in re.findall(r"([A-Za-z])([^A-Za-z]*)", d):
        numeros = [float(n) for n in re.findall(r"-?(?:\d*\.\d+|\d+)", cuerpo)]
        paso = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4}[orden]
        for i in range(0, len(numeros), paso):
            v = numeros[i : i + paso]
            if orden in "CS":
                if orden == "S":  # El primer control es el reflejo del anterior.
                    v = [*((2 * px - control[0], 2 * py - control[1]) if control else (px, py)), *v]
                camino.curveTo(*v)
                control, (px, py) = v[2:4], v[4:]
                continue
            px, py = (v[0], py) if orden == "H" else (px, v[0]) if orden == "V" else v
            (camino.moveTo if orden == "M" and not i else camino.lineTo)(px, py)
            control = None
    lienzo.saveState()
    lienzo.translate(x, arriba)
    lienzo.scale(lado / 24, -lado / 24)
    lienzo.setStrokeColor(AGUA)
    lienzo.setLineWidth(1.9)
    lienzo.setLineCap(1)
    lienzo.setLineJoin(1)
    lienzo.drawPath(camino, stroke=1, fill=0)
    lienzo.restoreState()
    return True


def con_signo(valor, texto=numero):
    """ "+1.5", "−2.8" o "0.0", con el signo de resta y no con guion."""
    if not round(valor, 1):
        return texto(0)
    return ("+" if valor > 0 else "−") + texto(abs(valor))


def cambio(dato):
    return con_signo(dato["puntos"]) if dato else "sin dato"


def comparacion(normal, porcentaje):
    """La clase de la API y, si aun así hay menos que lo típico, se dice."""
    if not normal:
        return "Sin historia para comparar", ""
    menos = normal["clase"] == "dentro" and porcentaje < normal["mediana"]
    return normal["texto"], ", aunque menos que lo típico" if menos else ""


def semana_en_palabras(dato):
    if not dato:
        return "Sin dato de la semana."
    if not round(dato["puntos"], 1):
        return "En la semana casi no cambió."
    verbo = "ganaron" if dato["puntos"] > 0 else "perdieron"
    return (
        f"En la semana {verbo} {volumen(abs(dato['volumen']))} millones de m³ "
        f"({numero(abs(dato['puntos']))} puntos de llenado)."
    )


def pagina_uno(hoja, datos):
    estado, cuencas = datos["cuencas"]["estado"], datos["cuencas"]["cuencas"]
    presas = {p["clave"]: p for p in datos["presas"]}
    hoja.bajar(12)
    hay_logo = logo(hoja.c, MARGEN, hoja.y + 18, 24)
    hoja.texto(MARGEN + 30 if hay_logo else MARGEN, "BATUC", 12, FUERTE, AGUA)
    hoja.bajar(30)
    hoja.texto(MARGEN, "Cómo están las presas de Sonora", 23, TITULO)
    hoja.bajar(17)
    hoja.texto(
        MARGEN, f"Lecturas del {fecha(datos['fecha'])}. Las que son de otro día lo dicen.", 10, color=GRIS
    )

    hoja.bajar(42)
    total = f"{volumen(estado['volumen'])} millones de m³"
    hoja.texto(MARGEN, total, 30, TITULO)
    hoja.bajar(6)
    hoja.parrafo(
        f"de agua en {len(estado['claves'])} presas: {numero(estado['porcentaje'])}% de su capacidad "
        f"({volumen(estado['capacidad'])} millones de m³).",
        11,
    )
    if estado["fuera"]:
        nombres = ", ".join(presas[clave]["nombre"] for clave in estado["fuera"])
        hoja.parrafo(f"El total no incluye, por falta de lectura reciente: {nombres}.", 9, color=GRIS)
    normal = estado["normal"]
    if normal:
        hoja.parrafo(
            f"Contra lo típico: las {len(normal['claves'])} presas con historia suficiente están al "
            f"{numero(normal['porcentaje'])}%; lo típico para estas fechas, desde {normal['desde']}, es "
            f"{numero(normal['mediana'])}%. {''.join(comparacion(normal, normal['porcentaje']))}.",
            10,
        )
    hoja.parrafo(semana_en_palabras(estado["semana"]), 10)

    hoja.bajar(30)
    for x, titulo, derecha in (
        (MARGEN, "Presa", False),
        (212, "Millones de m³", True),
        (224, "Llenado", False),
        (382, "%", True),
        (434, "En 7 días", True),
        (446, "Para la fecha", False),
    ):
        hoja.texto(x, titulo, 8, FUERTE, GRIS, derecha=derecha)
    hoja.bajar(5)
    hoja.raya()
    for cuenca in cuencas:
        hoja.bajar(18)
        hoja.texto(MARGEN, f"Cuenca {cuenca['nombre']}", 8, FUERTE, AGUA)
        for presa in (p for p in datos["presas"] if p["cuenca"] == cuenca["nombre"]):
            fila(hoja, presa, datos["fecha"])
    hoja.bajar(8)
    hoja.raya()
    hoja.parrafo(
        "Barra: lo azul es el agua que hay y el borde naranja, el tamaño de la presa. La raya negra es lo "
        "típico para estas fechas: la mitad de los años hubo más y la otra mitad, menos. «En 7 días» va "
        "en puntos de llenado.",
        8,
        color=GRIS,
    )
    hoja.pie()


def fila(hoja, presa, del_reporte):
    lectura, normal = presa["lectura"], presa["normal"]
    hoja.bajar(20)
    hoja.texto(MARGEN, presa["nombre"], 10, FUERTE, ancho=125)
    if not lectura:
        hoja.texto(224, "Sin lectura", 9, color=GRIS)
        hoja.bajar(10)
        return
    hoja.texto(212, volumen(lectura["volumen"]), 10, derecha=True, ancho=45)
    hoja.barra(224, 120, lectura["porcentaje"], normal and normal["mediana"])
    hoja.texto(382, f"{numero(lectura['porcentaje'])}%", 10, derecha=True, ancho=36)
    hoja.texto(434, cambio(presa["cambios"]["semana"]), 9, derecha=True, ancho=46)
    clase, menos = comparacion(normal, lectura["porcentaje"])
    hoja.texto(446, clase + ("," if menos else ""), 8.5)
    hoja.bajar(10)
    if menos:
        hoja.texto(446, menos.removeprefix(", "), 8.5)
    avisos = []
    if lectura["dias"] > 3:
        avisos.append(f"Lectura atrasada, de hace {lectura['dias']} días: {fecha(lectura['fecha'])}")
    elif lectura["fecha"] != del_reporte:
        avisos.append(f"Lectura del {fecha(lectura['fecha'])}")
    if lectura["dudosa"]:
        avisos.append("Dato dudoso, por confirmar")
    if avisos:
        hoja.texto(MARGEN, ". ".join(avisos), 7.5, ancho=390)


def movimientos(hoja, presas):
    con_dato = [p for p in presas if p["cambios"]["semana"]]
    con_dato.sort(key=lambda p: p["cambios"]["semana"]["volumen"])
    columnas = (
        (
            MARGEN,
            "Las que más subieron",
            [p for p in con_dato[::-1] if p["cambios"]["semana"]["volumen"] > 0],
        ),
        (320, "Las que más bajaron", [p for p in con_dato if p["cambios"]["semana"]["volumen"] < 0]),
    )
    hoja.bajar(15)
    for x, titulo, _ in columnas:
        hoja.texto(x, titulo, 9, FUERTE)
    for i in range(3):
        hoja.bajar(12)
        for x, _, lista in columnas:
            if i < len(lista):
                semana = lista[i]["cambios"]["semana"]
                texto = (
                    f"{lista[i]['nombre']}: {con_signo(semana['volumen'], volumen)} millones de m³ "
                    f"({cambio(semana)} puntos)"
                )
                hoja.texto(x, texto, 9, ancho=250)
            elif i == 0:
                hoja.texto(x, "Ninguna", 9, color=GRIS)


def tabla_cuencas(hoja, cuencas, nombres):
    hoja.bajar(13)
    for x, titulo, derecha in (
        (MARGEN, "Cuenca", False),
        (195, "Millones de m³", True),
        (260, "Llenado", True),
        (315, "En 7 días", True),
        (375, "Lo típico", True),
        (392, "Para la fecha", False),
    ):
        hoja.texto(x, titulo, 8, FUERTE, GRIS, derecha=derecha)
    notas = []
    for c in cuencas:
        normal, semana = c["normal"], c["semana"]
        usadas = [set(dato["claves"]) for dato in (normal, semana) if dato]
        faltan = [n for k, n in nombres.items() if k in c["claves"] and any(k not in u for u in usadas)]
        notas += faltan
        hoja.bajar(12)
        hoja.texto(MARGEN, c["nombre"] + (" *" if faltan else ""), 9)
        hoja.texto(195, volumen(c["volumen"]), 9, derecha=True)
        hoja.texto(260, f"{numero(c['porcentaje'])}%", 9, derecha=True)
        hoja.texto(315, cambio(semana), 9, derecha=True)
        hoja.texto(375, f"{numero(normal['mediana'])}%" if normal else "sin dato", 9, derecha=True)
        hoja.texto(392, "".join(comparacion(normal, normal and normal["porcentaje"])), 8)
    if notas:
        hoja.parrafo(
            f"* La comparación o el cambio de la semana no incluyen: {', '.join(notas)}.", 7.5, color=GRIS
        )


def rangos(hoja, datos):
    nombres = {p["clave"]: p["nombre"] for p in datos["presas"]}
    publicadas = [p for p in datos["proyecciones"] if p["publicada"]]
    if publicadas:
        hoja.bajar(13)
        hoja.texto(MARGEN, "Presa", 8, FUERTE, GRIS)
        hoja.texto(172, "Hoy", 8, FUERTE, GRIS, derecha=True)
        for x, plazo in zip((185, 385), publicadas[0]["plazos"], strict=False):
            hoja.texto(x, f"En {plazo['semanas']} semanas ({fecha(plazo['fecha'])})", 8, FUERTE, GRIS)
        for p in publicadas:
            hoja.bajar(12)
            hoja.texto(MARGEN, nombres[p["clave"]], 9, FUERTE, ancho=105)
            hoja.texto(172, f"{numero(p['desde']['porcentaje'], 0)}%", 9, derecha=True)
            for x, plazo in zip((185, 385), p["plazos"], strict=False):
                rango = plazo["rango"]
                abajo, arriba = rango["abajo"], rango["arriba"]
                texto = (
                    f"de {volumen(abajo['volumen'])} a {volumen(arriba['volumen'])} millones de m³ "
                    f"({numero(abajo['porcentaje'], 0)} a {numero(arriba['porcentaje'], 0)}%)"
                )
                hoja.texto(x, texto, 8.5, ancho=187)
            hoja.bajar(9)
            for x, plazo in zip((185, 385), p["plazos"], strict=False):
                prueba = plazo["prueba"]
                texto = (
                    f"error medio {numero(prueba['error_medio'])} puntos; "
                    f"acierta {numero(prueba['acierto'], 0)} de cada 100 veces"
                )
                hoja.texto(x, texto, 7.5, color=GRIS, ancho=187)
        hoja.parrafo(
            "No son una promesa: con el pasado, lo que pasó cayó dentro del rango las veces que se indica.",
            8,
            color=GRIS,
        )
    else:
        hoja.parrafo("Esta vez ninguna presa tiene un rango publicado.", 9)

    # Las presas con el mismo motivo van juntas.
    motivos = {}
    for p in datos["proyecciones"]:
        if not p["publicada"]:
            motivo = p["motivo"].removeprefix("No se muestra porque, al probarla con el pasado, ")
            motivos.setdefault(motivo.rstrip("."), []).append(nombres[p["clave"]])
    if motivos:
        hoja.bajar(4)
        hoja.parrafo("Sin rango, y por qué (al probar el método con el pasado):", 8.5, FUERTE)
        for motivo, lista in motivos.items():
            hoja.parrafo(f"{', '.join(lista)}: {motivo}.", 7.5)


def pagina_dos(hoja, datos):
    nombres = {p["clave"]: p["nombre"] for p in datos["presas"]}
    hoja.bajar(20)
    hoja.texto(MARGEN, "Qué cambió y qué puede pasar", 19, TITULO)
    hoja.bajar(4)

    hoja.seccion("En la última semana")
    movimientos(hoja, datos["presas"])
    hoja.seccion("Por cuenca")
    tabla_cuencas(hoja, datos["cuencas"]["cuencas"], nombres)
    hoja.seccion("Rango probable a 4 y 12 semanas")
    rangos(hoja, datos)

    hoja.seccion("De dónde viene el agua de Hermosillo")
    for origen in datos["hermosillo"]["fuentes"]:
        partes = [d["parte"] for d in origen["dichos"] if "%" in d["parte"]]
        if len(set(partes)) > 1:
            hoja.parrafo(
                f"{origen['origen'].split(',')[0]}: dos instituciones dan cifras distintas "
                f"({' y '.join(partes)}), y por eso van las dos.",
                8,
                FUERTE,
            )
        for dicho in origen["dichos"]:
            hoja.parrafo(
                f"{origen['origen']}: {dicho['parte']} ({dicho['quien']}, {fecha(dicho['fecha'])}).", 8
            )

    hoja.seccion("Qué no dice este reporte")
    hoja.parrafo(
        "No predice tandeos ni cortes de agua, ni dice cuántos días de agua quedan. No opina sobre la "
        "seguridad de una presa ni sustituye los avisos de Conagua o de Protección Civil. Donde falta un "
        "dato, se dice que falta.",
        8,
    )
    hoja.seccion("Fuentes")
    fuentes = (
        f"{f['nombre']} ({fecha(f['ultima_lectura']) if f['ultima_lectura'] else 'sin lecturas'})"
        for f in datos["estado"]["fuentes"]
    )
    hoja.parrafo(f"Con la fecha de su última lectura: {'; '.join(fuentes)}.", 7.5)
    hoja.bajar(14)
    hoja.texto(MARGEN, "Proyecto independiente, no es un documento oficial.", 9, FUERTE)
    hoja.pie()


def dibujar(datos, ruta):
    lienzo = Canvas(str(ruta), pagesize=letter, lang="es-MX", initialFontName=NORMAL)
    lienzo.setTitle(f"Cómo están las presas de Sonora, {fecha(datos['fecha'])}")
    for poner in (lienzo.setAuthor, lienzo.setCreator, lienzo.setProducer):
        poner("BATUC")
    lienzo.setSubject("Reporte semanal de las presas de Sonora")
    for pagina, pintar in enumerate((pagina_uno, pagina_dos), 1):
        pintar(Hoja(lienzo, pagina), datos)
        lienzo.showPage()
    lienzo.save()


def reunir(pedir):
    presas = pedir("/api/presas")["presas"]
    estado = pedir("/api/estado")
    return {
        "fecha": estado["ultima_lectura"],
        "presas": presas,
        "estado": estado,
        "cuencas": pedir("/api/cuencas"),
        "proyecciones": [pedir(f"/api/presas/{p['clave']}/proyeccion") for p in presas],
        "hermosillo": pedir("/api/ciudades/hermosillo"),
    }


def guardar(ruta, escribir):
    """Escribe con otro nombre y renombra al final, para que nadie baje un archivo a medias."""
    provisional = ruta.with_name(ruta.name + ".tmp")
    escribir(provisional)
    os.replace(provisional, ruta)


def generar(pedir, carpeta):
    datos = reunir(pedir)
    reportes = Path(carpeta) / "reportes"
    reportes.mkdir(parents=True, exist_ok=True)
    pdf = reportes / f"batuc-{datos['fecha']}.pdf"
    guardar(pdf, lambda ruta: dibujar(datos, ruta))
    guardar(reportes / "ultimo.pdf", lambda ruta: ruta.write_bytes(pdf.read_bytes()))
    documento = pypdfium2.PdfDocument(pdf.read_bytes())
    paginas = []
    for i in range(len(documento)):
        imagen = documento[i].render(scale=1200 / ANCHO).to_pil()
        guardar(reportes / f"ultimo-{i + 1}.webp", lambda ruta, i=imagen: i.save(ruta, "WEBP", quality=90))
        paginas.append(f"/reportes/ultimo-{i + 1}.webp")
    documento.close()
    aviso = {
        "fecha": datos["fecha"],
        "hora": datetime.now(timezone(timedelta(hours=-7))).isoformat(timespec="seconds"),
        "pdf": f"/reportes/{pdf.name}",
        "paginas": paginas,
    }
    guardar(reportes / "ultimo.json", lambda ruta: ruta.write_text(json.dumps(aviso), encoding="utf-8"))
    return pdf
