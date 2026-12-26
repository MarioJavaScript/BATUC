"""`python -m ingesta`: descarga, limpia, coteja y guarda en la base."""

import argparse
import os
import sys
from collections import defaultdict
from pathlib import Path

from . import base, fuentes
from .descarga import Descargas, Fallo
from .limpieza import coincide

SIH = "https://sih.conagua.gob.mx/basedatos/Presas/"
NOROESTE = "https://www.gob.mx/conagua/acciones-y-programas/noroeste"
SONORA = "https://datos.sonora.gob.mx/dataset/Recursos%20H%C3%ADdricos/download_resource/"
LIBROS = {
    "1941-1949": "f2333c5e-26ea-47c8-93ee-fda5e9106672",
    "1950-1959": "8826c8a0-75f2-49b0-bf48-907b57c3495d",
    "1960-1969": "4d1bb645-19da-407f-8182-b0be2d7b7485",
    "1970-1979": "c05fe66a-bdeb-4d53-ba93-beb315b98901",
    "1980-1989": "ffe3c845-1fc7-4a6c-ab21-3a1db1740fdd",
    "1990-1999": "fabf0415-7c55-4b01-948f-5cedfb58d4b3",
    "2000-2009": "458d5daa-d0d1-452d-9524-5ef871f7cbe9",
    "2010-2019": "43780905-3659-40c2-808d-471775de7664",
    "2020-2024": "213a4f46-7cd1-412f-aeec-4fab8193f51f",
}
SINAGUA = "https://raw.githubusercontent.com/Exmachia/Sinagua/main/"
SIN_SERIE = {"BICSO"}


class Corrida:
    def __init__(self, db, descargas):
        self.db, self.descargas = db, descargas
        self.capacidades = dict(db.execute("SELECT clave, capacidad FROM presas"))
        self.leidas, self.bien = defaultdict(int), defaultdict(int)
        self.fallos = defaultdict(list)

    def usar(self, fuente, url, nombre, leer, vigente=False, **opciones):
        """Baja (o reusa) un original y guarda lo que `leer` saque de él. Un fallo solo se anota."""
        original = None
        try:
            original = self.descargas.obtener(fuente, url, nombre, **opciones)
            self.leidas[fuente] += base.guardar(
                self.db, fuente, original.id, leer(original.contenido), vigente
            )
        except Exception as error:  # una fuente que falla no detiene a las demás
            motivo = str(error) if isinstance(error, Fallo) else f"error: {error}"
            if original:
                self.db.execute("UPDATE descargas SET resultado = ? WHERE id = ?", (motivo, original.id))
            self.fallos[fuente].append(f"{nombre}: {motivo}")
            return False
        self.bien[fuente] += 1
        return True

    def sonora(self):
        for decada, recurso in LIBROS.items():
            self.usar(
                "sonora",
                SONORA + recurso,
                f"{decada}.xlsx",
                lambda c: fuentes.leer_sonora(c, self.capacidades),
                una_vez=True,
            )

    def sina(self):
        self.usar(
            "sina",
            SINAGUA + "data/fuentes/sina_presas.csv.gz",
            "sina_presas.csv.gz",
            lambda c: fuentes.leer_sina(c, self.capacidades),
            una_vez=True,
        )

    def sinagua(self):
        funciono = self.usar(
            "sinagua",
            SINAGUA + "public/data/presas.json",
            "presas.json",
            lambda c: fuentes.leer_sinagua(c, self.capacidades),
            vigente=True,
        )
        for clave, capacidad in self.capacidades.items():
            if clave not in SIN_SERIE:
                self.usar(
                    "sinagua_pct",
                    f"{SINAGUA}public/data/presas/{clave}.json",
                    f"{clave}.json",
                    lambda c, k=clave, cap=capacidad: fuentes.leer_sinagua_pct(c, k, cap),
                    vigente=True,
                )
        return funciono

    def ocno(self):
        """Primero los boletines anteriores, en orden; al final el vigente, que manda."""
        vigente = None
        try:
            pagina = self.descargas.obtener("ocno", NOROESTE, "noroeste.html")
            vigente = fuentes.enlace_boletin(pagina.contenido, NOROESTE)
        except (Fallo, ValueError) as error:
            self.fallos["ocno"].append(f"página: {error}")
        with open(base.CATALOGO / "boletines.csv", encoding="utf-8") as archivo:
            anteriores = dict(linea.strip().split(",", 1) for linea in list(archivo)[1:] if linea.strip())
        catalogadas = {url: fecha for fecha, url in anteriores.items()}

        def boletin(url, **opciones):
            fechas = {catalogadas.get(url), fuentes.fecha_del_nombre(url)}
            return self.usar(
                "ocno",
                url,
                url.rsplit("/", 1)[-1],
                lambda c: fuentes.leer_boletin(c, self.capacidades, fechas),
                **opciones,
            )

        for url, _ in sorted(catalogadas.items(), key=lambda par: par[1]):
            if url != vigente:
                boletin(url, una_vez=True)
        return vigente is not None and boletin(vigente, vigente=True)

    def sih(self):
        """Una sola petición; los archivos por presa solo se piden si el catálogo llega como CSV."""
        nombre = "0_Catalogo_de_presas.csv"
        try:
            self.descargas.obtener("sih", SIH + nombre, nombre, intentos=1)
        except Fallo as error:
            self.fallos["sih"].append(f"{nombre}: {error}")
            return False
        for clave in self.capacidades:
            if clave not in SIN_SERIE:
                self.usar(
                    "sih",
                    f"{SIH}{clave}.csv",
                    f"{clave}.csv",
                    lambda c, k=clave: self._nuevas_del_sih(c, k),
                    vigente=True,
                )
        return self.bien["sih"] > 0

    def _nuevas_del_sih(self, contenido, clave):
        lecturas = list(fuentes.leer_sih(contenido, clave))
        otras = dict(
            self.db.execute(
                "SELECT fecha, volumen FROM (SELECT l.fecha, l.volumen, MIN(f.prioridad) FROM lecturas l"
                " JOIN fuentes f USING (fuente) WHERE l.clave = ? AND fuente <> 'sih' GROUP BY l.fecha)",
                (clave,),
            )
        )
        if not coincide({x.fecha: x.volumen for x in lecturas}, otras, self.capacidades[clave]):
            raise Fallo("error: no coincide con las demás fuentes")
        ultima = self.db.execute(
            "SELECT MAX(fecha) FROM lecturas WHERE clave = ? AND fuente = 'sonora'", (clave,)
        ).fetchone()[0]
        return [x for x in lecturas if x.fecha > (ultima or "")]


def informar(corrida, nuevas):
    db = corrida.db
    for (fuente,) in db.execute("SELECT fuente FROM fuentes ORDER BY prioridad"):
        texto = f"{fuente}: archivos leídos {corrida.bien[fuente]}, lecturas {corrida.leidas[fuente]}"
        if corrida.fallos[fuente]:
            texto += ". No se pudo: " + "; ".join(corrida.fallos[fuente])
        print(texto)
    cuenta = {
        tabla: db.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]
        for tabla in ("lecturas", "apartadas", "cotejo")
    }
    marcadas = db.execute("SELECT COUNT(*) FROM serie WHERE dudosa").fetchone()[0]
    print(
        f"\nLecturas guardadas: {cuenta['lecturas']} ({nuevas} nuevas). Apartadas: {cuenta['apartadas']}. "
        f"Dudosas: {marcadas}. Discrepancias entre fuentes: {cuenta['cotejo']}."
    )
    print("\nÚltima lectura de cada presa:")
    for nombre, fecha, volumen, fuente, dudosa in db.execute(
        "SELECT p.nombre, s.fecha, s.volumen, s.fuente, s.dudosa FROM presas p JOIN serie s USING (clave)"
        " WHERE s.fecha = (SELECT MAX(fecha) FROM lecturas WHERE clave = p.clave)"
        " ORDER BY p.capacidad DESC"
    ):
        marca = " (dudosa)" if dudosa else ""
        print(f"  {nombre}: {volumen:,.3f} hm³ el {fecha}, según {fuente}{marca}")
    faltan = [
        nombre
        for (nombre,) in db.execute(
            "SELECT nombre FROM fuentes WHERE fuente NOT IN (SELECT fuente FROM lecturas) ORDER BY prioridad"
        )
    ]
    if faltan:
        titulo = "Falta una fuente completa" if len(faltan) == 1 else "Faltan fuentes completas"
        print(
            f"\n{titulo}: {' y '.join(faltan)}. El motivo está arriba. Si fue un 503, es pasajero: "
            "vuelve a correr python -m ingesta. Si fue un 403, el sitio bloqueó: no insistas."
        )


def main(argumentos=None):
    opciones = argparse.ArgumentParser(prog="python -m ingesta", description=__doc__)
    opciones.add_argument("--sin-red", action="store_true", help="usa solo los originales ya guardados")
    red = not opciones.parse_args(argumentos).sin_red
    sys.stdout.reconfigure(encoding="utf-8")
    datos = Path(os.environ.get("BATUC_DATOS") or Path(__file__).parents[1] / "datos")
    datos.mkdir(parents=True, exist_ok=True)
    db = base.abrir(datos / "batuc.db")
    try:
        db.execute("BEGIN")
        base.cargar_catalogo(db)
        antes = db.execute("SELECT COUNT(*) FROM lecturas").fetchone()[0]
        corrida = Corrida(db, Descargas(db, datos, red))
        corrida.sonora()
        corrida.sina()
        sinagua = corrida.sinagua()
        ocno = corrida.ocno()
        sih = corrida.sih()  # al final: se compara contra las demás fuentes
        base.recalcular(db)
        db.execute("COMMIT")
        informar(corrida, db.execute("SELECT COUNT(*) FROM lecturas").fetchone()[0] - antes)
    finally:
        db.close()
    return 0 if sih or sinagua or ocno else 1


if __name__ == "__main__":
    sys.exit(main())
