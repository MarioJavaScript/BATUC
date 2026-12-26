"""Genera el fondo de la escena: Sonora de noche, con sus ríos y su contorno.

    python herramientas/fondo.py

Lee los originales de datos/originales/mapa/ (FUENTES dice de dónde salió cada uno) y escribe en
web/escena/ noche-*.webp, rios.geojson, sonora.geojson y escena.json. Tarda alrededor de un minuto.

Es fondo, no un dato: ninguna cifra de la página sale de aquí. El revelado cambia el tono, nunca la geometría.
La escala de pizarras y el contraste local vienen de SunCity 2.0.0 (compartido/revelado.py).
"""

import hashlib
import json
import math
import unicodedata
from datetime import date
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parents[1]
ESCENA, ORIGINALES = RAIZ / "web" / "escena", RAIZ / "datos" / "originales" / "mapa"

# El cuadro son 12 por 12 teselas de nivel 9 en Web Mercator. En Sonora, un píxel mide unos 267 m
NIVEL, X0, Y0, TESELAS = 9, 91, 206, 12
LADO, METROS = 256 * TESELAS, 267
VERSIONES = [("noche-3072.webp", 3072), ("noche-1600.webp", 1600)]  # escritorio y celular

# NOCHE es --pizarra-950, el fondo del mapa: la imagen termina en ese tono y así no se ve su orilla.
# La compresión lo conserva exacto con calidad 82; con otra, se nota
NOCHE, CALIDAD = np.array([8, 12, 18], np.float32), 82
LUNA = np.array([242, 246, 248], np.float32)  # --luna: la luz de las ciudades no lleva color
TONOS = [(0, NOCHE), (0.22, (13, 21, 27)), (0.5, (27, 39, 47)), (0.78, (58, 75, 84)), (1, (112, 129, 136))]
# La foto junta dos pasadas del satélite. Al oeste de esta línea (fila, columna) está la otra, con otra luz
COSTURA = [(0, 444), (717, 270), (983, 254), (1475, 188), (1966, 127), (2560, 66), (3071, 0)]

# Los ríos de las presas, que van encendidos: como los escribe OpenStreetMap, y su nombre y su cuenca
RIOS = {
    "yaqui": ("Yaqui", "Yaqui"),
    "bavispe": ("Bavispe", "Yaqui"),
    "moctezuma": ("Moctezuma", "Yaqui"),
    "aros": ("Aros", "Yaqui"),
    "mayo": ("Mayo", "Mayo"),
    "sonora": ("Sonora", "Sonora"),
    "san miguel": ("San Miguel", "Sonora"),
    "san miguel de horcasitas": ("San Miguel", "Sonora"),
    "matape": ("Mátape", "Mátape"),
    "altar": ("Altar", "Altar"),
    "magdalena": ("Magdalena", "Altar"),
    "asuncion": ("Asunción", "Altar"),
    "concepcion": ("Asunción", "Altar"),
}

GIBS = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best"
FUENTES = [
    {
        "insumo": "Imagen de satélite",
        "archivo": "terra_mosaico.png",
        "quien": "NASA GIBS, MODIS Terra, color corregido",
        "fecha": "2026-05-06",
        "url": f"{GIBS}/MODIS_Terra_CorrectedReflectance_TrueColor/default/2026-05-06/"
        "GoogleMapsCompatible_Level9/9/{y}/{x}.jpg",
        "licencia": "Uso libre con reconocimiento",
    },
    {
        "insumo": "Luces nocturnas",
        "archivo": "noche_mosaico.png",
        "quien": "NASA GIBS, VIIRS Black Marble",
        "fecha": "2016-01-01",
        "url": f"{GIBS}/VIIRS_Black_Marble/default/2016-01-01/GoogleMapsCompatible_Level8/8/{{y}}/{{x}}.png",
        "licencia": "Uso libre con reconocimiento",
    },
    {
        "insumo": "Relieve",
        "archivo": "dem/9_{x}_{y}.png",
        "quien": "Terrain Tiles, en AWS. Origen: INEGI, Relieve continental, 2016; "
        "USGS, 3DEP, GMTED2010 y SRTM; NOAA, ETOPO1",
        "fecha": None,
        "url": "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/9/{x}/{y}.png",
        "licencia": "Con reconocimiento: https://github.com/tilezen/joerd/blob/master/docs/attribution.md",
    },
    {
        "insumo": "Ríos",
        "archivo": "rios_osm.json",
        "quien": "Colaboradores de OpenStreetMap",
        "fecha": "2026-12-25",
        "url": "https://overpass-api.de/api/interpreter",
        "consulta": '[out:json];(way["waterway"="river"]["name"](25.8,-115.6,33.0,-107.6););out geom tags;',
        "licencia": "ODbL 1.0: https://www.openstreetmap.org/copyright",
    },
    {
        "insumo": "Contorno del estado",
        "archivo": "sonora_inegi.geojson",
        "quien": "INEGI, Marco Geoestadístico",
        "fecha": "2025-12",
        "url": "https://gaia.inegi.org.mx/wscatgeo/v2/geo/mgee/26",
        "licencia": "Términos de libre uso de la información del INEGI",
    },
]


# ── Cuentas de imagen ──────────────────────────────────────────


def a_pixel(lon, lat):
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2
    return ((lon + 180) / 360 * 2**NIVEL - X0) * 256, (y * 2**NIVEL - Y0) * 256


def a_grados(x, y):
    lat = math.atan(math.sinh(math.pi * (1 - 2 * (Y0 + y / 256) / 2**NIVEL)))
    return [round((X0 + x / 256) / 2**NIVEL * 360 - 180, 6), round(math.degrees(lat), 6)]


def desenfocar(a, radio):
    """Desenfoque gaussiano; el radio va en píxeles."""
    fy, fx = np.fft.fftfreq(LADO)[:, None], np.fft.rfftfreq(LADO)
    paso = np.exp(-2 * (np.pi * radio) ** 2 * (fx**2 + fy**2)).astype(np.float32)
    return np.fft.irfft2(np.fft.rfft2(a) * paso, s=a.shape).astype(np.float32)


def rampa(x, desde, hasta):
    t = np.clip((x - desde) / (hasta - desde), 0, 1)
    return t * t * (3 - 2 * t)


def leer_relieve():
    """Metros sobre el mar. Terrarium guarda la altura repartida en los tres colores."""
    alturas = np.zeros((LADO, LADO), np.float32)
    for i in range(TESELAS):
        for j in range(TESELAS):
            tesela = Image.open(ORIGINALES / "dem" / f"{NIVEL}_{X0 + i}_{Y0 + j}.png").convert("RGB")
            r, g, b = np.moveaxis(np.asarray(tesela, np.float32), -1, 0)
            alturas[j * 256 : j * 256 + 256, i * 256 : i * 256 + 256] = r * 256 + g + b / 256 - 32768
    return alturas


def mascara(anillos):
    """1 dentro del estado y 0 fuera, con la orilla suavizada."""
    m = Image.new("L", (LADO * 2, LADO * 2))
    for anillo in anillos:
        ImageDraw.Draw(m).polygon([(2 * x, 2 * y) for x, y in (a_pixel(*p) for p in anillo)], fill=255)
    return np.asarray(m.resize((LADO, LADO), Image.Resampling.BOX), np.float32) / 255


def limpiar(foto, alturas, estado):
    """Qué tan claro es el suelo, sin nubes, sin mar y sin la otra pasada. Devuelve también el mar."""
    filas, columnas = np.mgrid[0:LADO, 0:LADO].astype(np.float32)
    alto, bajo = foto.max(-1), foto.min(-1)
    # Fuera del estado, lo blanco se toma por nube; dentro solo hay una, sobre la sierra de Álamos
    blanco = rampa((alto - bajo) / np.maximum(alto, 0.01), 0.27, 0.14) * rampa(bajo, 0.36, 0.48)
    blanco *= np.where((columnas > 2500) & (filas > 2480), 1, 1 - estado)
    borde = np.interp(filas[:, 0], *zip(*COSTURA, strict=True))[:, None]
    util = rampa(columnas - borde, 8, 80) * (1 - np.clip(desenfocar(blanco, 7) * 3.2, 0, 1)) * (alto > 0.01)

    # El mar es lo que está a nivel cero, más el agua somera, que en la foto es turquesa. Al norte ya no hay
    turquesa = (foto[..., 2] > foto[..., 0] + 0.02) & (alturas < 25)
    mar = ((alturas <= 0) | turquesa) & (filas > 475) & (estado < 0.5)
    mar = np.clip(desenfocar(np.maximum(mar - estado, 0), 0.7), 0, 1)

    luz = (foto**2.2) @ np.array([0.35, 0.45, 0.20], np.float32)
    luz = np.clip(luz / np.percentile(luz[estado > 0.9], 99.2), 0, 1) ** 0.55
    # Lo tapado toma la claridad de lo que lo rodea; su detalle lo pone el relieve
    peso = util * (1 - mar) + 1e-4
    for hueco, radio in ((1 - util, 30), (mar, 8)):
        luz = luz * (1 - hueco) + desenfocar(luz * peso, radio) / desenfocar(peso, radio) * hueco
    return luz, mar


def sombrear(alturas, exageracion):
    """Relieve alumbrado desde el noroeste, a 40 grados."""
    dy, dx = np.gradient(alturas * exageracion / METROS)
    rumbo, altura = math.radians(315), math.radians(40)
    luz = math.sin(altura) + math.cos(altura) * (dy * math.cos(rumbo) - dx * math.sin(rumbo))
    return luz / np.sqrt(1 + dx * dx + dy * dy)


def trama(alturas, radio, piso):
    """Crestas y cañadas: qué tan arriba o abajo está cada punto de su alrededor, según lo usual en la zona.
    Con menos de `piso` metros no se nota: así el ruido de las planicies no parece relieve."""
    d = alturas - desenfocar(alturas, radio)
    return np.clip(d / (2.2 * np.sqrt(desenfocar(d * d, 40) + piso**2)), -1, 1)


def revelar(luz, mar, alturas, estado, luces):
    """La noche: foto, relieve y luces en la escala de pizarras, con Sonora más clara que lo que la rodea."""
    dentro, tierra = estado > 0.5, np.maximum(alturas, 0)
    sombra = 0.55 * sombrear(desenfocar(tierra, 0.7), 2.6) + 0.45 * sombrear(desenfocar(tierra, 3), 5)
    sierra = rampa(desenfocar(np.abs(tierra - desenfocar(tierra, 6)), 14), 6, 34)
    fino = np.clip((luz - desenfocar(luz, 5)) * 3.2, -0.3, 0.3) * (1 - 0.6 * sierra)
    t = 0.87 * (luz - desenfocar(luz, 45)) + 0.3 * luz + 0.36 * fino - 0.05 * sierra + 0.6 * sombra
    t += 0.15 * trama(tierra, 2.2, 3.2) + 0.15 * trama(tierra, 9, 11)
    # La sierra es más oscura por su vegetación: se empareja para que se lea igual que el desierto
    t -= 0.75 * desenfocar(t, 110)
    abajo, arriba = np.percentile(t[dentro], [1.5, 99])
    t = np.clip((t - abajo) / (arriba - abajo), 0, 1) ** 0.85
    marcas, colores = zip(*TONOS, strict=True)
    color = np.stack([np.interp(t, marcas, [c[k] for c in colores]) for k in range(3)], -1)

    # Fuera del estado baja la luz, y antes de la orilla de la imagen ya es noche
    y, x = np.mgrid[-1 : 1 : LADO * 1j, -1 : 1 : LADO * 1j].astype(np.float32)
    orilla = np.maximum(rampa(1 - (np.abs(x) ** 5 + np.abs(y) ** 5) ** 0.2, 0, 0.24), estado)
    cerca = np.clip(desenfocar(estado, 120) * 2, 0, 1)
    fuerza = (estado + (1 - estado) * (0.26 + 0.26 * cerca)) * orilla * (1 - mar)
    color = NOCHE + (color - NOCHE) * fuerza[..., None]

    # Las ciudades son un resplandor que deja ver el terreno, no una mancha
    ciudad = np.clip((luces @ np.array([0.4, 0.4, 0.2], np.float32) - 0.26) / 0.7, 0, 1)
    brillo = desenfocar(ciudad, 2.6) * (0.03 + 0.22 * t)
    brillo += sum(desenfocar(ciudad, radio) * peso for radio, peso in ((6, 0.06), (15, 0.1), (40, 0.16)))
    brillo = np.clip(brillo, 0, 1) * np.maximum(estado, 0.45 * orilla)
    return color + (LUNA - color) * brillo[..., None]


# ── Trazos ─────────────────────────────────────────────────────


def simplificar(linea, tolerancia):
    """Douglas-Peucker: quita los puntos que no mueven el trazo más que la tolerancia, en píxeles."""
    p = np.array([a_pixel(*q) for q in linea])
    quedan, pendientes = {0, len(p) - 1}, [(0, len(p) - 1)]
    while pendientes:
        a, b = pendientes.pop()
        if b - a < 2:
            continue
        (dx, dy), tramo = p[b] - p[a], p[a + 1 : b] - p[a]
        largo = math.hypot(dx, dy)
        lejos = np.abs(tramo[:, 0] * dy - tramo[:, 1] * dx) / largo if largo else np.hypot(*tramo.T)
        if lejos.max() > tolerancia:
            k = a + 1 + int(lejos.argmax())
            quedan.add(k)
            pendientes += [(a, k), (k, b)]
    return [[round(v, 4) for v in linea[k]] for k in sorted(quedan)]


def largo_px(linea):
    p = np.array([a_pixel(*q) for q in linea])
    return float(np.hypot(*np.diff(p, axis=0).T).sum())


def unir(tramos):
    """Encadena los tramos que comparten un extremo: sin empalmes, el trazo no deja puntos más brillantes."""
    lineas = []
    while tramos:
        linea = tramos.pop()
        while vecino := next((t for t in tramos if {t[0], t[-1]} & {linea[0], linea[-1]}), None):
            tramos.remove(vecino)
            if linea[-1] not in (vecino[0], vecino[-1]):
                linea = linea[::-1]
            linea += (vecino if vecino[0] == linea[-1] else vecino[::-1])[1:]
        lineas.append(linea)
    return lineas


def trazar_rios(estado):
    """Los ríos con nombre, recortados al estado: uno por uno los de las presas y juntos los demás."""
    tramos_de = {}
    for via in json.loads((ORIGINALES / "rios_osm.json").read_text(encoding="utf-8"))["elements"]:
        nombre = unicodedata.normalize("NFD", via["tags"]["name"]).encode("ascii", "ignore").decode().lower()
        rio, tramo = RIOS.get(nombre.removeprefix("rio "), (None, None)), []
        for p in [*via["geometry"], None]:
            x, y = a_pixel(p["lon"], p["lat"]) if p else (-1, -1)
            if 0 <= x < LADO and 0 <= y < LADO and estado[int(y), int(x)] > 0.5:
                tramo.append((p["lon"], p["lat"]))
                continue
            if len(tramo) > 1:
                tramos_de.setdefault(rio, []).append(tramo)
            tramo = []
    if faltan := set(RIOS.values()) - set(tramos_de):
        print("  OpenStreetMap no trae:", ", ".join(rio for rio, _ in faltan))
    rasgos = []
    for (rio, cuenca), tramos in sorted(tramos_de.items(), key=str):
        lineas = [simplificar(linea, 0.45) for linea in unir(tramos) if largo_px(linea) > 20]
        rasgos.append(rasgo("MultiLineString", lineas, {"rio": rio, "cuenca": cuenca} if rio else {}))
    return rasgos


# ── Salida ─────────────────────────────────────────────────────


def rasgo(tipo, coordenadas, datos):
    return {"type": "Feature", "properties": datos, "geometry": {"type": tipo, "coordinates": coordenadas}}


def anotar(nombre, **datos):
    crudo = (ESCENA / nombre).read_bytes()
    print(f"  {nombre}: {len(crudo) / 1000:.0f} kB")
    return {"archivo": nombre, **datos, "bytes": len(crudo), "sha256": hashlib.sha256(crudo).hexdigest()}


def escribir(nombre, contenido, **formato):
    texto = json.dumps(contenido, ensure_ascii=False, **formato) + "\n"
    (ESCENA / nombre).write_text(texto, encoding="utf-8", newline="\n")


def escribir_trazos(nombre, rasgos):
    escribir(nombre, {"type": "FeatureCollection", "features": rasgos}, separators=(",", ":"))
    return anotar(nombre)


def main():
    contorno = json.loads((ORIGINALES / "sonora_inegi.geojson").read_text(encoding="utf-8"))["features"][0]
    anillos = [[p[:2] for p in poligono[0]] for poligono in contorno["geometry"]["coordinates"]]
    foto, luces = (Image.open(ORIGINALES / f"{n}_mosaico.png").convert("RGB") for n in ("terra", "noche"))
    # Las luces vienen un nivel arriba y con media tesela de más a cada lado: se llevan al mismo cuadro
    luces = luces.crop((128, 0, 128 + LADO // 2, LADO // 2)).resize((LADO, LADO), Image.Resampling.BICUBIC)
    foto, luces = (np.asarray(imagen, np.float32) / 255 for imagen in (foto, luces))

    estado, alturas = mascara(anillos), leer_relieve()
    luz, mar = limpiar(foto, alturas, estado)
    escena = Image.fromarray(revelar(luz, mar, alturas, estado, luces).round().astype(np.uint8))
    versiones = []
    for nombre, lado in VERSIONES:
        copia = escena if lado == LADO else escena.resize((lado, lado), Image.Resampling.LANCZOS)
        copia.save(ESCENA / nombre, "WEBP", quality=CALIDAD, method=6)
        versiones.append(anotar(nombre, ancho=lado, alto=lado))
    estado_simple = [[simplificar(anillo, 0.5)] for anillo in anillos if largo_px(anillo) > 25]

    registro = {
        "que_es": "Fondo del mapa. No es un dato: ninguna cifra de la página sale de aquí",
        "esquinas": [a_grados(0, 0), a_grados(LADO, 0), a_grados(LADO, LADO), a_grados(0, LADO)],
        "versiones": versiones,
        "rios": escribir_trazos("rios.geojson", trazar_rios(estado)),
        "contorno": escribir_trazos("sonora.geojson", [rasgo("MultiPolygon", estado_simple, {})]),
        "fuentes": FUENTES,
        "generado": date.today().isoformat(),
    }
    escribir("escena.json", registro, indent=1)


if __name__ == "__main__":
    main()
