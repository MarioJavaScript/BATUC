import gzip
import io
import json
import zipfile
from pathlib import Path

import pytest

from ingesta import fuentes
from ingesta.fuentes import Lectura

MUESTRAS = Path(__file__).parent / "muestras"
CAPACIDADES = {
    "AOBSO": 3023.14,
    "PECSO": 2833.07,
    "ARCSO": 1200,
    "LCDSO": 703.38,
    "BICSO": 392.6,
    "ARLSO": 219.52,
    "PMOSO": 121.202,
    "CHTSO": 41.47,
    "IRASO": 16.16,
}
MAYO = "https://www.gob.mx/x/BOLETIN_OCNO_-_16_Mayo_2024.pdf"


def libro(filas):
    """Un .xlsx mínimo con celdas de texto."""
    espacio = "http://schemas.openxmlformats.org"
    hoja = "".join(
        "<row>" + "".join(f'<c t="inlineStr"><is><t>{v}</t></is></c>' for v in fila) + "</row>"
        for fila in filas
    )
    partes = {
        "[Content_Types].xml": f'<Types xmlns="{espacio}/package/2006/content-types"/>',
        "_rels/.rels": f'<Relationships xmlns="{espacio}/package/2006/relationships"><Relationship Id="r1" '
        f'Type="{espacio}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        "</Relationships>",
        "xl/workbook.xml": f'<workbook xmlns="{espacio}/spreadsheetml/2006/main" xmlns:r="{espacio}'
        '/officeDocument/2006/relationships"><sheets><sheet name="Hoja1" sheetId="1" r:id="r1"/>'
        "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{espacio}/package/2006/relationships">'
        f'<Relationship Id="r1" Type="{espacio}/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{espacio}/spreadsheetml/2006/main"><sheetData>'
        f"{hoja}</sheetData></worksheet>",
    }
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w") as archivo:
        for nombre, texto in partes.items():
            archivo.writestr(nombre, texto)
    return salida.getvalue()


def test_sonora_solo_miercoles_y_claves_del_catalogo():
    contenido = libro(
        [
            ("Clave", "Fecha", "Almacenamiento"),
            ("CHTSO", "2024/09/18", "1,010.5"),  # miércoles
            ("CHTSO", "2024/09/19", "11"),
            ("CHTSO", "2024/09/11", "-"),
            ("AGZCH", "2024/09/18", "5"),
        ]
    )
    assert list(fuentes.leer_sonora(contenido, CAPACIDADES)) == [Lectura("CHTSO", "2024-09-18", 1010.5)]


def test_sina():
    texto = "clave,fecha,almac,namo,name\nAOBSO,1991-01-02,2767.5,1,2\nZZZ,1991-01-02,1,1,2\nAOBSO,x,,1,2\n"
    contenido = gzip.compress(texto.encode())
    assert list(fuentes.leer_sina(contenido, CAPACIDADES)) == [Lectura("AOBSO", "1991-01-02", 2767.5)]


def test_sinagua_volumen_y_rechazo():
    presas = [
        {"c": "CHTSO", "act": 10.9, "pct": 26.2, "fecha": "2026-12-23"},
        {"c": "IRASO", "act": 5.0, "pct": 78.0, "fecha": "2026-12-23"},
        {"c": "OTRA", "act": 1, "pct": 1, "fecha": "2026-12-23"},
    ]
    buena, mala = fuentes.leer_sinagua(json.dumps(presas), CAPACIDADES)
    assert buena == Lectura("CHTSO", "2026-12-23", 10.868)
    assert (mala.clave, mala.volumen) == ("IRASO", 5.0) and mala.motivo


def test_sinagua_porcentajes_solo_despues_del_sina():
    contenido = json.dumps([["2025-04-23", 50], ["2025-04-30", 50], ["2025-05-07", None]])
    assert list(fuentes.leer_sinagua_pct(contenido, "ARCSO", 1200)) == [Lectura("ARCSO", "2025-04-30", 600)]


def test_sih_formato_supuesto():
    contenido = (MUESTRAS / "sih_formato_supuesto.csv").read_bytes().decode().encode("latin-1")
    assert list(fuentes.leer_sih(contenido, "CHTSO")) == [
        Lectura("CHTSO", "2026-12-16", 10.8),
        Lectura("CHTSO", "2026-12-18", 10.9),
    ]
    with pytest.raises(ValueError, match="encabezado"):
        list(fuentes.leer_sih(b"Fecha,Volumen\n", "CHTSO"))


def test_sih_recorte_de_un_archivo_real():
    lecturas = list(fuentes.leer_sih((MUESTRAS / "sih_CHTSO_recorte.csv").read_bytes(), "CHTSO"))
    assert lecturas == [Lectura("CHTSO", "2026-12-23", 10.803), Lectura("CHTSO", "2026-12-24", 10.803)]


def test_enlace_y_fecha_del_boletin():
    pagina = b'<a href="/cms/uploads/BOLETIN_OCNO_-__09_Dic_2025.pdf">x</a>'
    url = fuentes.enlace_boletin(pagina, "https://www.gob.mx/conagua/x")
    assert url == "https://www.gob.mx/cms/uploads/BOLETIN_OCNO_-__09_Dic_2025.pdf"
    assert fuentes.fecha_del_nombre(url) == "2025-12-09"
    assert fuentes.fecha_del_nombre(MAYO) == "2024-05-16"
    with pytest.raises(ValueError):
        fuentes.enlace_boletin(b"<html></html>", url)


def test_boletin_real():
    contenido = (MUESTRAS / "BOLETIN_OCNO_-_16_Mayo_2024.pdf").read_bytes()
    lecturas = list(fuentes.leer_boletin(contenido, CAPACIDADES, {"2024-05-16"}))
    assert {x.clave for x in lecturas} == set(CAPACIDADES)
    assert len(lecturas) == 27 and not any(x.motivo for x in lecturas)
    assert [(x.fecha, x.volumen) for x in lecturas if x.clave == "BICSO"] == [
        ("2023-05-16", 26.4),
        ("2024-05-15", 11.592),
        ("2024-05-16", 11.559),
    ]


def test_boletin_con_otra_fecha_o_capacidad():
    contenido = (MUESTRAS / "BOLETIN_OCNO_-_16_Mayo_2024.pdf").read_bytes()
    with pytest.raises(ValueError, match="fecha"):
        list(fuentes.leer_boletin(contenido, CAPACIDADES, {"2024-05-17"}))
    lecturas = fuentes.leer_boletin(contenido, CAPACIDADES | {"AOBSO": 100}, {"2024-05-16"})
    assert {x.clave for x in lecturas if x.motivo} == {"AOBSO"}
