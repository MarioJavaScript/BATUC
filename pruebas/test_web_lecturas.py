"""Método, Reporte y 404 en un navegador real: que quepan, digan lo de la API y se usen con teclado."""

import json
from datetime import date, timedelta

import pytest
from conftest import MAL_ACOMODADO
from PIL import Image
from test_web import TAMANOS, cifra, en_palabras, expect

HOY = date(2026, 12, 25)
cada_tamano = pytest.mark.parametrize("tamano", TAMANOS, ids=lambda t: str(t[0]))


@pytest.fixture(scope="module")
def reportes(servidor, tmp_path_factory):
    """Un servidor con carpeta propia: `reportes(dias)` deja un reporte de esa edad; con None, ninguno."""
    datos = tmp_path_factory.mktemp("datos")
    carpeta = datos / "reportes"
    carpeta.mkdir()
    for i in (1, 2):
        Image.new("RGB", (120, 155), "white").save(carpeta / f"ultimo-{i}.webp")

    with servidor(datos, BATUC_HOY=HOY.isoformat()) as pedir:

        def dejar(dias):
            (carpeta / "ultimo.json").unlink(missing_ok=True)
            if dias is not None:
                dia = HOY - timedelta(days=dias)
                (carpeta / f"batuc-{dia}.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
                anotado = {
                    "fecha": str(dia),
                    "hora": f"{dia}T09:30:00-07:00",
                    "pdf": f"/reportes/batuc-{dia}.pdf",
                    "paginas": ["/reportes/ultimo-1.webp", "/reportes/ultimo-2.webp"],
                }
                (carpeta / "ultimo.json").write_text(json.dumps(anotado), encoding="utf-8")
            return pedir

        yield dejar


@pytest.fixture
def abrir_reporte(abrir):
    def _abrir(pedir, tamano=(1440, 900), antes=None):
        pagina = abrir(f"{pedir.url}/reporte/", tamano, antes)
        pagina.locator("#bajar:not([aria-busy])").wait_for()
        return pagina

    return _abrir


@pytest.fixture
def abrir_metodo(abrir, sitio):
    def _abrir(tamano=(1440, 900)):
        pagina = abrir(f"{sitio.url}/metodo/", tamano)
        for zona in ("fuentes", "ejemplo", "pruebas", "fallas"):
            pagina.locator(f"#vivo-{zona}:not([aria-busy])").wait_for(state="attached")
        return pagina

    return _abrir


@cada_tamano
def test_metodo_cabe_y_carga_limpia(abrir_metodo, tamano):
    pagina = abrir_metodo(tamano)
    assert pagina.evaluate(MAL_ACOMODADO) == []
    assert pagina.avisos == []


@cada_tamano
def test_la_tabla_de_la_prueba_dice_lo_que_dice_la_api(abrir_metodo, sitio, tamano):
    pagina, presas = abrir_metodo(tamano), sitio("/api/presas")["presas"]
    assert pagina.locator(".pruebas tbody").count() == len(presas)
    for clave in (p["clave"] for p in presas):
        dicho = sitio(f"/api/presas/{clave}/proyeccion")
        fila = pagina.locator(f'.pruebas tbody:has(a[href="/#presa={clave}"])')
        assert fila.locator(".presa").inner_text() == dicho["nombre"]
        titulo = "Muestran proyección" if dicho["publicada"] else "No la muestran, y por qué"
        assert fila.evaluate("n => n.parentElement.caption.textContent") == titulo
        plazos, pruebas = dicho["plazos"], [p["prueba"] for p in dicho["plazos"]]
        assert fila.locator(".plazo").all_text_contents() == [f"{p['semanas']} semanas" for p in plazos]
        assert fila.locator(".sc-num").all_text_contents() == [
            texto
            for p in pruebas
            for texto in (
                f"{cifra(p['acierto'])}%",
                cifra(p["error_medio"]),
                cifra(p["error_si_no_cambia"]),
                f"{cifra(p['acierto_sin_estirar'])}%",
            )
        ]
        motivo = [dicho["motivo"].rstrip(".") + "."] if dicho["motivo"] else []
        assert fila.locator(".motivo").all_text_contents() == motivo


def test_las_fuentes_dicen_lo_que_dice_la_api(abrir_metodo, sitio):
    pagina, fuentes = abrir_metodo(), sitio("/api/estado")["fuentes"]
    en_orden = pagina.locator("[data-fuente]").evaluate_all("ns => ns.map(n => n.dataset.fuente)")
    assert en_orden == [f["fuente"] for f in fuentes]
    for f in fuentes:
        lectura, descarga = pagina.locator(f'[data-fuente="{f["fuente"]}"] [data-vivo]').all_inner_texts()
        assert lectura == (en_palabras(f["ultima_lectura"]) if f["ultima_lectura"] else "Sin dato")
        if ultima := f["ultima_descarga"]:
            dia, hora = ultima["hora"][:10], ultima["hora"][11:16]
            assert descarga.startswith(f"{en_palabras(dia)}, {hora}")
            assert "HTTP" not in descarga  # el resultado va en palabras
        else:
            assert descarga == "Sin dato"


@cada_tamano
def test_reporte_dice_lo_que_dice_la_api_y_cabe(abrir_reporte, reportes, tamano):
    pedir = reportes(1)
    pagina, dicho = abrir_reporte(pedir, tamano), pedir("/api/reporte")
    expect(pagina.locator("#bajar")).to_contain_text(f"Con lecturas hasta el {en_palabras(dicho['fecha'])}.")
    assert pagina.locator("#bajar a[download]").get_attribute("href") == dicho["pdf"]
    assert pagina.request.get(pedir.url + dicho["pdf"]).headers["content-type"] == "application/pdf"
    imagenes = pagina.locator(".hoja img")
    assert imagenes.evaluate_all("ns => ns.map(n => n.getAttribute('src'))") == dicho["paginas"]
    assert all(imagenes.evaluate_all("ns => ns.map(n => n.alt)"))
    pagina.wait_for_function("[...document.querySelectorAll('.hoja img')].every(n => n.naturalWidth)")
    assert pagina.evaluate(MAL_ACOMODADO) == []
    assert pagina.avisos == []


def test_ver_completa_con_teclado(abrir_reporte, reportes):
    pagina = abrir_reporte(reportes(1))
    enlace, hoja = pagina.get_by_role("link", name="Ver completa").nth(1), pagina.locator("#completa")
    enlace.focus()
    pagina.keyboard.press("Enter")
    expect(hoja).to_be_visible()
    expect(hoja.locator("h2")).to_have_text("Página 2")
    expect(pagina.locator("#completa-hoja")).to_be_focused()
    pagina.keyboard.press("Escape")
    expect(hoja).to_be_hidden()
    expect(enlace).to_be_focused()


@pytest.mark.parametrize("dias", [10, 11])
def test_reporte_viejo_avisa_con_mas_de_diez_dias(abrir_reporte, reportes, dias):
    aviso = abrir_reporte(reportes(dias)).locator(".sc-aviso--amarillo")
    if dias > 10:
        expect(aviso).to_contain_text(f"hace {dias} días")
    else:
        expect(aviso).to_have_count(0)


@cada_tamano
def test_sin_reporte_lo_dice_y_cabe(abrir_reporte, reportes, tamano):
    pagina = abrir_reporte(reportes(None), tamano)
    expect(pagina.locator(".sc-vacio__titulo")).to_have_text("Todavía no se ha hecho ningún reporte")
    expect(pagina.locator(".hoja, #bajar a[download], .sc-aviso--rojo")).to_have_count(0)
    assert pagina.evaluate(MAL_ACOMODADO) == []
    assert [a for a in pagina.avisos if "404" not in a] == []


def test_reporte_con_falla_se_recupera_al_reintentar(abrir_reporte, reportes):
    ruta = "**/api/reporte"
    pagina = abrir_reporte(reportes(1), antes=lambda p: p.route(ruta, lambda r: r.abort()))
    expect(pagina.get_by_role("alert")).to_contain_text("No pudimos traer el reporte")
    pagina.unroute(ruta)
    pagina.get_by_role("button", name="Reintentar").press("Enter")
    expect(pagina.locator(".hoja")).to_have_count(2)
    expect(pagina.get_by_role("alert")).to_have_count(0)
    expect(pagina.locator("#bajar a[download]")).to_be_focused()


@cada_tamano
@pytest.mark.parametrize("ruta", ["no-existe", "una/ruta/muy/honda"])
def test_404_cabe_con_sus_estilos_en_cualquier_ruta(abrir, sitio, tamano, ruta):
    pagina = abrir(f"{sitio.url}/{ruta}", tamano)
    expect(pagina.locator("h1")).to_have_text("Esta página no existe")
    assert "Archivo" in pagina.locator("h1").evaluate("n => getComputedStyle(n).fontFamily")
    assert pagina.get_by_role("link", name="Ir al mapa").evaluate("n => new URL(n.href).pathname") == "/"
    # El horizonte del dibujo se sale a propósito: la página no debe crecer con él, y lo demás se mide sin él
    assert pagina.evaluate("document.documentElement.scrollWidth") == tamano[0]
    pagina.add_style_tag(content=".torre { display: none }")
    assert pagina.evaluate(MAL_ACOMODADO) == []
    # Una sola queja: la propia respuesta 404. Otra más sería un estilo o una imagen que no llegó
    assert ["404" in a for a in pagina.avisos] == [True]
