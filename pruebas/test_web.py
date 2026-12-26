"""La página de las presas en un navegador real: que diga lo mismo que la API, que quepa y que se use."""

import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations

import pandas as pd
import pytest
from conftest import BASE, MAL_ACOMODADO
from test_nucleo_vs_python import cargar, normal

expect = pytest.importorskip("playwright.sync_api", reason="Falta playwright").expect

TAMANOS = [(360, 780), (768, 1024), (1440, 900)]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio"]
MESES += ["julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# En cuántos renglones quedó el texto de cada elemento
RENGLONES = """ns => ns.map(n => {
  const r = document.createRange();
  r.selectNodeContents(n);
  return r.getClientRects().length;
})"""
CAJAS = (
    "ns => ns.map(n => { const c = n.getBoundingClientRect(); return [c.left, c.top, c.right, c.bottom]; })"
)
TABLA = "rs => rs.map(r => [...r.cells].map(c => c.textContent))"
ROTULOS = ".rotulo:not(.rotulo--fuera) .pildora"
# El mismo «normal» calculado por el núcleo en WebAssembly y por el servidor
NUCLEO_CONTRA_API = """async () => {
  const {aDia, prepararSerie} = await import('/nucleo.js'), malas = [];
  const pedir = ruta => fetch(`/api/${ruta}`).then(r => r.json());
  const campos = ['anios', 'desde', 'p10', 'p25', 'mediana', 'p75', 'p90', 'con_menos'];
  for (const {clave, lectura, normal} of (await pedir('presas')).presas) {
    const serie = await prepararSerie(await pedir(`presas/${clave}/serie`));
    const aqui = serie.normal(aDia(lectura.fecha), lectura.porcentaje);
    if (!normal !== !aqui) malas.push(clave);
    const distintos = campos.filter(c => normal && Math.abs(aqui[c] - normal[c]) > 1e-9);
    malas.push(...distintos.map(c => `${clave} ${c}`));
  }
  return malas;
}"""
SIN_WEBGL = """const de = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function (tipo, ...resto) {
  return /webgl/.test(tipo) ? null : de.call(this, tipo, ...resto);
};"""


def cifra(v, decimales=1):
    """Como la escribe la página: coma de millar, un decimal y sin signo en el cero."""
    v = Decimal(v).quantize(Decimal(1).scaleb(-decimales), ROUND_HALF_UP)  # f"{28.25:.1f}" daría 28.2
    return re.sub(r"^-(?=[0.,]*$)", "", f"{v:,}").replace("-", "−")


def cambio(volumen):
    cuanto = cifra(abs(volumen))
    return "asi no cambió" if cuanto == "0.0" else f"{cuanto} millones de m³"


def redondo(v, mayor=None):
    """Los volúmenes grandes van sin decimal; en los chicos el decimal es el dato."""
    return cifra(v, 0 if (v if mayor is None else mayor) >= 100 else 1)


def en_palabras(dia):
    a, m, d = map(int, str(dia).split("-"))
    return f"{d} de {MESES[m - 1]} de {a}"


def renglon(presa):
    return f'.presa[href="#presa={presa["clave"]}"]'


def encimadas(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


@pytest.fixture
def abrir(abrir):
    """La de conftest, pero espera a que las presas estén puestas; en pantalla ancha, también el mapa."""

    def _abrir(url, tamano=(1440, 900), antes=None):
        pagina = abrir(url, tamano, antes)
        pagina.locator("#escenario:not([aria-busy])").wait_for()
        if tamano[0] >= 900 and not antes:
            pagina.locator("#escenario[data-viva]").wait_for()
            pagina.locator(ROTULOS).first.wait_for()
        return pagina

    return _abrir


@pytest.mark.parametrize("tamano", TAMANOS, ids=lambda t: str(t[0]))
@pytest.mark.parametrize(
    ("lugar", "espera"),
    [
        ("", ".presa"),
        ("presa=PECSO", "#expediente .ficha"),
        ("presa=ARCSO", "#expediente .ficha"),
        ("presa=BICSO", "#expediente .ficha"),
        ("cuenca=Yaqui", "#expediente .cifra"),
        ("ciudad=hermosillo", ".fuente"),
        ("fecha=2011-06-01", "[data-tiempo]"),
    ],
)
def test_cada_pantalla_carga_limpia_y_cabe(abrir, sitio, tamano, lugar, espera):
    pagina = abrir(f"{sitio.url}/#{lugar}", tamano)
    pagina.locator(espera).first.wait_for()
    assert pagina.evaluate(MAL_ACOMODADO) == []
    assert pagina.avisos == []


def test_cabe_en_cualquier_ancho(abrir, sitio):
    """Una sola página que se va ensanchando, de un teléfono chico a un escritorio."""
    pagina, mal = abrir(sitio.url, (320, 780)), {}
    for ancho in [*range(320, 620, 3), *range(620, 1441, 20)]:
        pagina.set_viewport_size({"width": ancho, "height": 780})
        if fuera := pagina.evaluate(MAL_ACOMODADO):
            mal[ancho] = fuera
    assert mal == {}


@pytest.mark.parametrize("tamano", TAMANOS, ids=lambda t: str(t[0]))
def test_titulo_y_lista_dicen_lo_que_dice_la_api(abrir, sitio, tamano):
    pagina, total = abrir(sitio.url, tamano), sitio("/api/cuencas")["estado"]
    assert cifra(total["volumen"], 0) in pagina.locator("#titulo").inner_text()
    resumen = pagina.locator("#resumen").inner_text()
    assert f"{cifra(total['porcentaje'])}% de los {cifra(total['capacidad'], 0)} millones" in resumen
    assert f"{cifra(total['normal']['mediana'])}%" in resumen
    presas = sitio("/api/presas")["presas"]
    assert pagina.locator(".presa").count() == len(presas)
    for p in presas:
        fila, lleno = pagina.locator(renglon(p)), "n => Number(n.style.getPropertyValue('--lleno'))"
        assert fila.locator(".presa-pct").inner_text() == f"{cifra(p['lectura']['porcentaje'])}%"
        assert fila.locator(".nivel").evaluate(lleno) == pytest.approx(p["lectura"]["porcentaje"])
        if semana := p["cambios"]["semana"]:
            assert cambio(semana["volumen"]) in fila.text_content()


@pytest.mark.parametrize("tamano", TAMANOS, ids=lambda t: str(t[0]))
@pytest.mark.parametrize("fecha", ["", "#fecha=2003-06-04"], ids=["hoy", "2003"])
def test_las_barras_miden_lo_mismo_y_nada_se_parte(abrir, sitio, tamano, fecha):
    """El largo de la barra es el dato: si una mide distinto, engaña."""
    pagina = abrir(f"{sitio.url}/{fecha}", tamano)
    if fecha:
        pagina.locator(".nivel--sin-dato").first.wait_for()
    anchos = [der - izq for izq, _, der, _ in pagina.locator(".presa .nivel").evaluate_all(CAJAS)]
    assert max(anchos) - min(anchos) < 0.5
    assert set(pagina.locator(".presa-pct").evaluate_all(RENGLONES)) == {1}


def test_expediente_completo(abrir, sitio):
    p, hoja = sitio("/api/presas/PECSO"), abrir(f"{sitio.url}/#presa=PECSO").locator("#expediente")
    hoja.locator(".ficha").wait_for()
    texto, normal, lectura = hoja.inner_text(), p["normal"], p["lectura"]
    assert hoja.locator(".cifra-numero").inner_text() == cifra(lectura["volumen"])
    esperados = [
        en_palabras(lectura["fecha"]),
        *(cifra(v) for v in (lectura["porcentaje"], p["capacidad"], p["capacidad_maxima"])),
        *(cambio(c["volumen"]) for c in p["cambios"].values() if c),
        *(cifra(normal[k]) for k in ("p25", "mediana", "p75")),
        normal["texto"],
        f"En {normal['con_menos']} de los {normal['anios']} años",
        *(u["quien"] for u in p["usuarios"]),
        "Estas cifras no coinciden",
        "Descargar la historia en CSV",
    ]
    assert [e for e in esperados if e not in texto] == []
    assert hoja.locator(".mas tbody tr").evaluate_all(TABLA) == [
        [str(a["anio"]), cifra(a["volumen"]), f"{cifra(a['porcentaje'])}%"]
        if a["fecha"]
        else [str(a["anio"]), "sin dato", ""]
        for a in p["anios"]
    ]


def como_le_fue(plazos):
    """Los números de la prueba con el pasado, como salen en la tabla."""
    return [
        [
            f"{p['semanas']} semanas",
            f"{cifra(p['prueba']['acierto'] / 10)} de 10",
            f"{cifra(p['prueba']['error_medio'])} puntos",
            cifra(p["prueba"]["casos"], 0),
        ]
        for p in plazos
    ]


def proyecciones(sitio):
    return [sitio(f"/api/presas/{p['clave']}/proyeccion") for p in sitio("/api/presas")["presas"]]


def test_la_proyeccion_dice_lo_de_la_api(abrir, sitio):
    dada = next((d for d in proyecciones(sitio) if d["publicada"]), None)
    if not dada:
        pytest.skip("Hoy ninguna presa publica proyección")
    plazos, pagina = dada["plazos"], abrir(f"{sitio.url}/#presa={dada['clave']}")
    pagina.locator(".plazos").wait_for()
    for plazo, visto in zip(plazos, pagina.locator(".plazos li").all_inner_texts(), strict=True):
        abajo, centro, arriba = (plazo["rango"][k] for k in ("abajo", "centro", "arriba"))
        de, medio, a = (redondo(v["volumen"], arriba["volumen"]) for v in (abajo, centro, arriba))
        assert f"{en_palabras(plazo['fecha'])}, en {plazo['semanas']} semanas" in visto
        assert f"Entre {de} y {a} millones de m³" in visto
        assert f"De {cifra(abajo['porcentaje'])} a {cifra(arriba['porcentaje'])}% de su capacidad" in visto
        assert f"{medio} ({cifra(centro['porcentaje'])}%)" in visto
    assert pagina.locator(".pruebas tbody tr").evaluate_all(TABLA) == como_le_fue(plazos)
    # En la gráfica, las flechas llegan a los dos plazos y se oye su rango
    grafica = pagina.locator(".anio .grafica-control")
    grafica.focus()
    for plazo in plazos:
        pagina.keyboard.press("ArrowRight")
        abajo, arriba = (cifra(plazo["rango"][k]["porcentaje"]) for k in ("abajo", "arriba"))
        oido = grafica.get_attribute("aria-valuetext")
        assert oido.startswith(f"{en_palabras(plazo['fecha'])}: {abajo} a {arriba}%")


def test_sin_proyeccion_se_dice_por_que(abrir, sitio):
    calladas = [d for d in proyecciones(sitio) if not d["publicada"]]
    if not calladas:
        pytest.skip("Hoy todas las presas publican proyección")
    for dada in calladas:
        pagina = abrir(f"{sitio.url}/#presa={dada['clave']}", TAMANOS[0])
        pagina.locator("#expediente .ficha").wait_for()
        assert dada["motivo"] in pagina.locator("#expediente").inner_text()
        assert pagina.locator(".plazos, .g-rango").count() == 0
        assert pagina.locator(".pruebas tbody tr").evaluate_all(TABLA) == como_le_fue(dada["plazos"] or [])


def repetir(p, serie, anio):
    """El nivel por semana si se repite ese año (D23), y dónde se detiene la cuenta (D32): (semana, lado)."""
    hoy, nivel, cap = pd.Timestamp(p["lectura"]["fecha"]), p["lectura"]["porcentaje"], p["capacidad"]
    inicio = (hoy - pd.DateOffset(years=hoy.year - anio)).date()

    def en(semana):
        dia = inicio + timedelta(weeks=semana)
        cerca = (dia + timedelta(n) for n in (0, -1, 1, -2, 2, -3, 3))
        return next((serie[d] for d in cerca if d in serie), None)

    niveles = {}
    if en(0) is None:
        return niveles, None
    for semana in range(53):
        if (volumen := en(semana)) is not None:
            valor = nivel + 100 * (volumen - en(0)) / cap
            if not 0 <= valor <= 100 * p["capacidad_maxima"] / cap:
                return niveles, (semana, "abajo" if valor < 0 else "arriba")
            niveles[semana] = valor
    return niveles, None


@pytest.fixture(scope="module")
def cuentas(sitio):
    """clave → (la presa, lo que da `repetir` cada año), de las que tienen un año completo."""
    todas = {}
    for clave in (p["clave"] for p in sitio("/api/presas")["presas"]):
        p, lecturas = sitio(f"/api/presas/{clave}"), sitio(f"/api/presas/{clave}/serie")["lecturas"]
        serie = {date.fromisoformat(x["fecha"]): x["volumen"] for x in lecturas}
        anios = {a["anio"]: repetir(p, serie, a["anio"]) for a in p["anios"]}
        if any(52 in niveles for niveles, _ in anios.values()):
            todas[clave] = p, anios
    return todas


@pytest.mark.parametrize(
    ("lado", "frase"),
    [("abajo", "no alcanzaría el agua de hoy"), ("arriba", "llegaría a su capacidad máxima")],
)
def test_si_se_repite_cualquier_anio(abrir, sitio, cuentas, lado, frase):
    """Todos los años del simulador contra la misma cuenta hecha aquí, en una presa que hoy tope de ese lado.
    Si ninguna topa, se prueba la primera y esa parte no se revisa."""
    topan = [c for c, (_, anios) in cuentas.items() if any(t and t[1] == lado for _, t in anios.values())]
    clave = [*topan, *cuentas][0]
    p, anios = cuentas[clave]
    pagina, completos, lados = abrir(f"{sitio.url}/#presa={clave}"), {}, set()
    control, elegido = pagina.locator("#repetir-anio"), pagina.locator(".repetir strong")
    abre = int(elegido.inner_text())

    def dicho(nivel, unidad=""):
        return f"{redondo(nivel * p['capacidad'] / 100)}{unidad} ({cifra(nivel)}%)"

    def cuando(semana):
        return en_palabras(date.fromisoformat(p["lectura"]["fecha"]) + timedelta(weeks=semana))

    control.focus()
    pagina.keyboard.press("Home")
    for _ in range(int(control.get_attribute("max")) + 1):
        anio, texto = int(elegido.inner_text()), pagina.locator(".repetir-texto").inner_text()
        niveles, tope = anios[anio]
        if tope:
            lados.add(tope[1])
            assert f"de {anio}" in texto
            assert cuando(tope[0]) in texto
            assert (frase in texto) == (tope[1] == lado)
            simulador = pagina.locator("section", has=control).inner_text()
            assert not re.search(r"(?<![\d.,])0(\.0)? millones", simulador)
        else:
            fin, bajo = max(niveles), min(niveles, key=niveles.get)
            otros = {0: "No bajaría del nivel de hoy", fin: "Ese sería su punto más bajo"}
            minimo = f"Su punto más bajo sería de {dicho(niveles[bajo])}, el {cuando(bajo)}"
            assert f"en {anio}, la presa tendría {dicho(niveles[fin], ' millones de m³')}" in texto
            assert otros.get(bajo, minimo) in texto
            if fin == 52:
                completos[anio] = niveles[52]
        pagina.keyboard.press("ArrowRight")
    assert (lado in lados) == bool(topan)
    assert abre == max(completos)
    atajos = pagina.get_by_role("button", name="El que la dejaría").all_inner_texts()
    extremos = [f(completos, key=completos.get) for f in (max, min)]
    assert [int(a[-4:]) for a in atajos] == (extremos if extremos[0] != extremos[1] else [])


@pytest.mark.parametrize("tamano", [TAMANOS[0], TAMANOS[2]], ids=lambda t: str(t[0]))
def test_se_usa_con_teclado(abrir, sitio, tamano):
    pagina = abrir(sitio.url, tamano)
    pagina.keyboard.press("Tab")
    assert pagina.evaluate("document.activeElement.textContent") == "Saltar al contenido"
    enlace = pagina.locator('.presa[href="#presa=PECSO"]')
    enlace.focus()
    pagina.keyboard.press("Enter")
    pagina.locator("#expediente[open] h1:focus").wait_for()
    pagina.keyboard.press("Escape")
    pagina.locator("#expediente:not([open])").wait_for(state="hidden")
    assert enlace.evaluate("e => e === document.activeElement")
    assert pagina.evaluate("location.hash") == ""


def test_los_diez_rotulos_se_leen(abrir, sitio):
    """Cada píldora con su columna: las diez a la vista y ninguna encima de otra."""
    pagina = abrir(sitio.url)
    pagina.wait_for_timeout(1500)
    cajas = pagina.locator(ROTULOS).evaluate_all(CAJAS)
    assert len(cajas) == len(sitio("/api/presas")["presas"])
    assert not [par for par in combinations(cajas, 2) if encimadas(*par)]


@pytest.mark.parametrize("dia", ["2003-06-04", "1994-09-14"])
def test_una_fecha_pasada_dice_lo_que_dice_la_serie(abrir, sitio, dia):
    """En 1994 Punta de Agua tenía lecturas, pero de hacía meses: es «sin dato», no el último valor."""
    pagina = abrir(sitio.url)
    de_hoy = pagina.locator(".presa").all_text_contents()
    pagina.goto(f"{sitio.url}/#fecha={dia}")
    pagina.locator("[data-tiempo]").wait_for()
    assert en_palabras(dia) in pagina.locator("#panel-nota").inner_text()
    desde, (fichas, series) = date.fromisoformat(dia) - timedelta(7), cargar()
    for p in sitio("/api/presas")["presas"]:
        serie = sitio(f"/api/presas/{p['clave']}/serie?desde={desde}&hasta={dia}")["lecturas"]
        esperado = f"{cifra(serie[-1]['porcentaje'])}%" if serie else "sin dato"
        assert pagina.locator(f"{renglon(p)} .presa-pct").inner_text() == esperado, p["nombre"]
        # Lo que solo se oye también es de esa fecha: lo típico de entonces, y nada del cambio de hoy
        oido = pagina.locator(f"{renglon(p)} .sc-solo-lector").text_content()
        clave, cuando = p["clave"], pd.Timestamp(dia)
        tipico = serie and normal([series[clave]], [fichas.capacidad[clave]], cuando, serie[-1]["porcentaje"])
        assert oido == (f". Lo típico es {cifra(tipico['mediana'])}%." if tipico else "."), p["nombre"]
    pagina.locator("#volver").click()
    assert pagina.locator(".presa").all_text_contents() == de_hoy


def test_la_linea_del_tiempo_corre_se_detiene_y_regresa(abrir, sitio):
    pagina = abrir(f"{sitio.url}/#fecha=2003-06-04")
    pagina.locator("[data-tiempo]").wait_for()
    pagina.locator("#tiempo").focus()
    pagina.keyboard.press("ArrowRight")
    pagina.locator('#tiempo[aria-valuetext="11 de junio de 2003"]').wait_for()
    pagina.locator("#reproducir").click()
    pagina.locator('#reproducir[aria-label="Pausar"]').wait_for()
    pagina.locator("#reproducir").click()
    pagina.locator("#volver").click()
    pagina.locator("#titulo").wait_for()
    assert pagina.locator("#tiempo-fecha").inner_text() == "Hoy"
    assert pagina.evaluate("location.hash") == ""
    assert pagina.avisos == []


def test_el_tiempo_y_el_expediente_no_conviven(abrir, sitio):
    """El expediente habla de hoy: al mover el tiempo se cierra, y nunca se ven dos fechas a la vez."""
    pagina = abrir(f"{sitio.url}/#presa=PECSO")
    pagina.locator("#expediente .ficha").wait_for()
    pagina.locator("#tiempo").focus()
    pagina.keyboard.press("PageDown")
    pagina.locator("[data-tiempo]").wait_for()
    pagina.locator("#expediente").wait_for(state="hidden")
    assert re.fullmatch(r"#fecha=\d{4}-\d\d-\d\d", pagina.evaluate("location.hash"))
    assert pagina.evaluate("document.activeElement.id") == "tiempo"
    # El año en grande no tapa ningún rótulo, tampoco al acercar el mapa
    for _ in range(3):
        pagina.wait_for_timeout(1500)
        [anio], rotulos = (pagina.locator(q).evaluate_all(CAJAS) for q in (".fecha-grande", ROTULOS))
        assert not [r for r in rotulos if encimadas(anio, r)]
        pagina.locator("#acercar").click()
    pagina.go_back()
    pagina.locator("#expediente[open] .ficha").wait_for()
    assert pagina.locator("[data-tiempo]").count() == 0
    # Si la dirección trae las dos cosas, gana la fecha
    pagina.goto(f"{sitio.url}/#presa=PECSO&fecha=2005-05-18")
    pagina.locator("[data-tiempo]").wait_for()
    pagina.locator("#expediente").wait_for(state="hidden")
    assert pagina.evaluate("location.hash") == "#fecha=2005-05-18"


def test_el_buscador_lleva_a_presas_cuencas_y_ciudades(abrir, sitio):
    pagina = abrir(sitio.url, TAMANOS[0])
    expect(pagina.locator("#buscar optgroup")).to_have_count(3)
    assert pagina.evaluate("scrollY") == 0
    pagina.locator("#buscar").select_option("ciudad=dr-041")
    pagina.locator(".fuente").first.wait_for()
    assert pagina.locator("#ciudad-lista").input_value() == "dr-041"
    pagina.locator("#buscar").select_option("presa=PECSO")
    pagina.locator("#expediente[open] .ficha").wait_for()


def test_al_girar_la_tableta_el_expediente_sigue_abierto(abrir, sitio):
    """De pie es una ventana sobre la página; acostada, un panel junto al mapa."""
    pagina = abrir(f"{sitio.url}/#presa=PECSO", (768, 1024))
    pagina.locator("#expediente:modal .ficha").wait_for()
    pagina.set_viewport_size({"width": 1024, "height": 768})
    pagina.locator("#expediente[open]:not(:modal) .ficha").wait_for()
    pagina.set_viewport_size({"width": 768, "height": 1024})
    pagina.locator("#expediente:modal .ficha").wait_for()
    assert pagina.evaluate("location.hash") == "#presa=PECSO"


def test_el_nucleo_del_navegador_da_lo_mismo_que_la_api(abrir, sitio):
    assert abrir(sitio.url).evaluate(NUCLEO_CONTRA_API) == []


@pytest.mark.parametrize(("dias", "tono"), [(5, "amarillo"), (12, "rojo")])
def test_dato_viejo_se_avisa_en_grande(abrir, servidor, ultima, dias, tono):
    with servidor(BASE.parent, BATUC_HOY=(ultima + timedelta(dias)).isoformat()) as pedir:
        pagina = abrir(pedir.url, TAMANOS[0])
        aviso = pagina.locator(f"#avisos .sc-aviso--{tono}.sc-aviso--grande")
        assert f"de hace {dias} días" in aviso.inner_text()
        assert en_palabras(ultima.isoformat()) in aviso.inner_text()
        nueva = next(p for p in pedir("/api/presas")["presas"] if p["lectura"]["dias"] == dias)
        pagina.goto(f"{pedir.url}/#presa={nueva['clave']}")
        pagina.locator(f"#expediente .sc-aviso--{tono}.sc-aviso--grande").wait_for()


def test_sin_base_dice_que_no_hay_datos(abrir, servidor, tmp_path):
    with servidor(tmp_path) as pedir:
        pagina = abrir(pedir.url, TAMANOS[0])
        assert pagina.locator("#titulo").inner_text() == "Todavía no hay datos"
        assert "python -m ingesta" in pagina.locator("#resumen").inner_text()
        assert not pagina.locator("#lista").is_visible()


def test_si_la_api_no_contesta_se_puede_reintentar(abrir, sitio):
    pagina = abrir(sitio.url, TAMANOS[0], antes=lambda p: p.route("**/api/**", lambda r: r.abort()))
    assert "No pudimos conectar" in pagina.locator("#resumen .sc-aviso--rojo").inner_text()
    pagina.unroute("**/api/**")
    pagina.get_by_role("button", name="Reintentar").click()
    pagina.locator(".presa").first.wait_for()
    # Ya con datos, una falla en el expediente no borra lo que se veía
    pagina.route("**/api/presas/PECSO*", lambda r: r.abort())
    pagina.locator('.presa[href="#presa=PECSO"]').click()
    pagina.locator("#expediente .sc-aviso--rojo").wait_for()
    assert pagina.locator("#expediente .cifra-numero").is_visible()


def test_sin_webgl_lo_demas_funciona(abrir, sitio):
    pagina = abrir(sitio.url, antes=lambda p: p.add_init_script(SIN_WEBGL))
    pagina.get_by_text("Este navegador no puede mostrar el mapa en 3D").wait_for()
    pagina.locator(".presa").first.click()
    pagina.locator("#expediente .ficha").wait_for()
