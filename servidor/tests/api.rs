use std::{
    fs,
    path::{Path, PathBuf},
    thread,
    time::Duration,
};

use axum::{
    Router,
    body::{Body, to_bytes},
    http::{HeaderMap, Request, StatusCode, header},
};
use chrono::NaiveDate;
use rusqlite::Connection;
use serde_json::{Value, json};
use servidor::api::{Config, app};
use tower::ServiceExt;

/// El esquema sale de la ingesta, para que las pruebas usen el contrato de verdad.
fn esquema() -> &'static str {
    let fuente = include_str!("../../ingesta/base.py");
    fuente.split_once("ESQUEMA = \"\"\"").and_then(|(_, resto)| resto.split_once("\"\"\"")).unwrap().0
}

struct Carpeta(PathBuf);

impl Carpeta {
    fn new(nombre: &str) -> Self {
        let ruta = std::env::temp_dir().join(format!("batuc-{nombre}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&ruta);
        fs::create_dir_all(ruta.join("web")).unwrap();
        Self(ruta)
    }

    fn base(&self, sql: &str) {
        Connection::open(self.0.join("batuc.db")).unwrap().execute_batch(sql).unwrap();
    }

    fn app(&self, hoy: &str) -> Router {
        app(Config {
            datos: self.0.clone(),
            web: self.0.join("web"),
            hoy: Some(hoy.parse::<NaiveDate>().unwrap()),
        })
    }
}

impl Drop for Carpeta {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

/// Dos presas en la cuenca Yaqui: `UNA` con un 1 de junio por año desde 2000 y `SOL` sin lecturas.
fn sembrar(carpeta: &Carpeta) {
    let mut sql = String::from(esquema());
    sql += "
    INSERT INTO presas VALUES ('UNA', 'Una, la \"grande\"', 'Primera', 'M', 'R', 'Yaqui', 'AP/RI',
      200, 300, 29, -110, 1950, 'ficha');
    INSERT INTO presas VALUES ('SOL', 'Sola', 'Segunda', 'M', 'R', 'Yaqui', 'CA', 100, 150, 28, -109,
      NULL, 'ficha');
    INSERT INTO fuentes VALUES ('sih', 2, 'Conagua, SIH', 'https://sih', 0);
    INSERT INTO fuentes VALUES ('pct', 6, 'Calculada', 'https://pct', 1);
    INSERT INTO descargas VALUES (1, 'sih', 'u', '2020-06-01T10:00:00-07:00', 200, 1, 'h', 'a', 'ok');
    INSERT INTO usuarios VALUES ('x', 'Equis', 'ciudad', 'Pozos', NULL, 'la mitad', NULL, 'Q', '2023', 'u');
    INSERT INTO usuarios VALUES ('x', 'Equis', 'ciudad', 'Acueducto', 'UNA', '35%', 'n', 'Q', '2020-01-01', 'u');
    INSERT INTO usuarios VALUES ('x', 'Equis', 'ciudad', 'Acueducto', 'UNA', '25%', NULL, 'R', '2020-02-01', 'u');
    INSERT INTO usuarios VALUES ('r', 'Riego', 'riego', 'Sistema', 'UNA', 'sin dato', NULL, 'Q', '2020', 'u');
    INSERT INTO usuarios VALUES ('r', 'Riego', 'riego', 'Sistema', 'SOL', 'sin dato', NULL, 'Q', '2020', 'u');
    INSERT INTO apartadas VALUES ('UNA', '1999-01-01', 'sih', 999, 'imposible');
    INSERT INTO cotejo VALUES ('UNA', '2020-06-01', 'sih', 100, 'pct', 90);";
    // 2000 a 2019 guardan de 10 a 48 hm3, es decir de 5 % a 24 %.
    for anio in 2000..2020 {
        let volumen = 10 + 2 * (anio - 2000);
        sql += &format!("INSERT INTO lecturas VALUES ('UNA', '{anio}-06-01', 'sih', {volumen}, 1, 0);");
    }
    sql += "
    INSERT INTO lecturas VALUES ('UNA', '2020-05-25', 'pct', 90, 1, 1);
    INSERT INTO lecturas VALUES ('UNA', '2020-06-01', 'sih', 100.12345, 1, 0);
    INSERT INTO lecturas VALUES ('UNA', '2020-06-01', 'pct', 90, 1, 0);";
    carpeta.base(&sql);
}

async fn pedir(app: &Router, ruta: &str) -> (StatusCode, HeaderMap, Vec<u8>) {
    let peticion = Request::get(ruta).body(Body::empty()).unwrap();
    let (partes, cuerpo) = app.clone().oneshot(peticion).await.unwrap().into_parts();
    (partes.status, partes.headers, to_bytes(cuerpo, usize::MAX).await.unwrap().to_vec())
}

async fn leer(app: &Router, ruta: &str) -> Value {
    let (estado, cabeceras, cuerpo) = pedir(app, ruta).await;
    assert_eq!(estado, StatusCode::OK, "{ruta}: {}", String::from_utf8_lossy(&cuerpo));
    assert_eq!(cabeceras[header::CACHE_CONTROL], "no-cache");
    serde_json::from_slice(&cuerpo).unwrap()
}

#[tokio::test]
async fn presas_y_ficha() {
    let carpeta = Carpeta::new("presas");
    sembrar(&carpeta);
    let app = carpeta.app("2020-06-03");

    let todas = leer(&app, "/api/presas").await;
    assert_eq!(todas["hoy"], "2020-06-03");
    let [una, sola] = todas["presas"].as_array().unwrap().as_slice() else { panic!() };
    assert_eq!(una["usos"], json!(["Abastecer a la población", "Riego"]));
    assert_eq!(
        una["lectura"],
        json!({"fecha": "2020-06-01", "volumen": 100.12345, "porcentaje": 50.061725, "fuente": "sih",
               "fuente_nombre": "Conagua, SIH", "fuente_url": "https://sih", "reconstruida": false,
               "dudosa": false, "dias": 2, "aviso": "al_dia"})
    );
    assert_eq!(una["cambios"]["semana"]["fecha"], "2020-05-25");
    assert_eq!(una["cambios"]["mes"], Value::Null);
    assert_eq!(una["cambios"]["anio"]["fecha"], "2019-06-01");
    assert_eq!(una["normal"]["anios"], 20);
    assert_eq!(una["normal"]["mediana"], 14.5);
    assert_eq!(una["normal"]["clase"], "muy_por_encima");
    assert_eq!(una["normal"]["texto"], "Muy por encima de lo normal");
    assert_eq!(
        (&sola["lectura"], &sola["normal"], &sola["inicio"]),
        (&Value::Null, &Value::Null, &Value::Null)
    );

    let ficha = leer(&app, "/api/presas/UNA").await;
    assert_eq!(
        (&ficha["clave"], &ficha["lecturas"], &ficha["primera"]),
        (&json!("UNA"), &json!(22), &json!("2000-06-01"))
    );
    assert_eq!(ficha["usuarios"].as_array().unwrap().len(), 3);
    assert!(!ficha["banda"].as_array().unwrap().is_empty());

    let vieja = leer(&carpeta.app("2020-06-09"), "/api/presas").await;
    assert_eq!(vieja["presas"][0]["lectura"]["aviso"], "rojo");
    assert_eq!(vieja["presas"][0]["lectura"]["dias"], 8);
}

#[tokio::test]
async fn anios_concuerdan_con_lo_normal() {
    let carpeta = Carpeta::new("anios");
    sembrar(&carpeta);
    // Un año sin lectura y otro con más agua que ahora.
    carpeta.base(
        "DELETE FROM lecturas WHERE fecha = '2005-06-01';
         UPDATE lecturas SET volumen = 150 WHERE fecha = '2010-06-01';",
    );
    let app = carpeta.app("2020-06-03");

    let ficha = leer(&app, "/api/presas/UNA").await;
    let anios = ficha["anios"].as_array().unwrap();
    assert_eq!((anios.len(), &anios[0]["anio"], &anios[20]["anio"]), (21, &json!(2020), &json!(2000)));
    assert_eq!(anios[0]["fecha"], ficha["lectura"]["fecha"]);
    assert_eq!(anios[15], json!({"anio": 2005, "fecha": null, "volumen": null, "porcentaje": null}));
    let antes: Vec<f64> = anios[1..].iter().filter_map(|a| a["porcentaje"].as_f64()).collect();
    let ahora = ficha["lectura"]["porcentaje"].as_f64().unwrap();
    assert_eq!(ficha["normal"]["con_menos"], antes.iter().filter(|p| **p < ahora).count());
    assert_eq!(ficha["normal"]["anios"], antes.len());
    assert_eq!(leer(&app, "/api/presas/SOL").await["anios"], json!([]));
}

#[tokio::test]
async fn serie_y_descarga() {
    let carpeta = Carpeta::new("serie");
    sembrar(&carpeta);
    let app = carpeta.app("2020-06-03");

    let serie = leer(&app, "/api/presas/UNA/serie?desde=2019-01-01&hasta=2020-05-31").await;
    assert_eq!(serie["capacidad"], 200.0);
    assert_eq!(
        serie["lecturas"],
        json!([
            {"fecha": "2019-06-01", "volumen": 48.0, "porcentaje": 24.0, "fuente": "sih", "dudosa": false},
            {"fecha": "2020-05-25", "volumen": 90.0, "porcentaje": 45.0, "fuente": "pct", "dudosa": true},
        ])
    );
    let toda = leer(&app, "/api/presas/UNA/serie").await;
    assert_eq!(toda["lecturas"].as_array().unwrap().len(), 22);
    assert_eq!(toda["lecturas"][21]["volumen"], 100.123);

    let (estado, cabeceras, cuerpo) = pedir(&app, "/api/presas/UNA/serie.csv").await;
    assert_eq!(estado, StatusCode::OK);
    assert_eq!(cabeceras[header::CONTENT_TYPE], "text/csv; charset=utf-8");
    assert_eq!(cabeceras[header::CONTENT_DISPOSITION], "attachment; filename=\"batuc-UNA-2020-06-01.csv\"");
    let texto = String::from_utf8(cuerpo).unwrap();
    let renglones: Vec<&str> = texto.lines().collect();
    assert_eq!(renglones.len(), 23);
    assert_eq!(
        renglones[0],
        "\u{feff}presa,clave,fecha,volumen_hm3,porcentaje,capacidad_hm3,fuente,volumen_reconstruido,lectura_dudosa"
    );
    assert_eq!(renglones[21], "\"Una, la \"\"grande\"\"\",UNA,2020-05-25,90.000,45.000,200,Calculada,sí,sí");
}

#[tokio::test]
async fn cuencas_ciudades_y_estado() {
    let carpeta = Carpeta::new("cuencas");
    sembrar(&carpeta);
    let app = carpeta.app("2020-06-03");

    let cuencas = leer(&app, "/api/cuencas").await;
    let estado = &cuencas["estado"];
    assert_eq!((&estado["claves"], &estado["fuera"]), (&json!(["UNA"]), &json!(["SOL"])));
    assert_eq!((&estado["capacidad"], &estado["normal"]["claves"]), (&json!(200.0), &json!(["UNA"])));
    assert_eq!(cuencas["cuencas"][0]["nombre"], "Yaqui");
    assert_eq!(cuencas["cuencas"][0]["volumen"], 100.12345);

    assert_eq!(
        leer(&app, "/api/ciudades").await,
        json!([{"id": "x", "nombre": "Equis", "tipo": "ciudad"}, {"id": "r", "nombre": "Riego", "tipo": "riego"}])
    );
    let ciudad = leer(&app, "/api/ciudades/x").await;
    assert_eq!(ciudad["tipo"], "ciudad");
    assert_eq!(ciudad["fuentes"][0]["origen"], "Pozos");
    assert_eq!(ciudad["fuentes"][0]["presa"], Value::Null);
    assert_eq!(ciudad["fuentes"][1]["presa"]["clave"], "UNA");
    assert_eq!(ciudad["fuentes"][1]["dichos"].as_array().unwrap().len(), 2);
    let riego = leer(&app, "/api/ciudades/r").await;
    assert_eq!(riego["fuentes"].as_array().unwrap().len(), 2, "una por cada presa del sistema");

    let estado = leer(&app, "/api/estado").await;
    assert_eq!(estado["ultima_lectura"], "2020-06-01");
    assert_eq!(
        estado["fuentes"][0],
        json!({"fuente": "sih", "nombre": "Conagua, SIH", "url": "https://sih",
               "ultima_descarga": {"hora": "2020-06-01T10:00:00-07:00", "resultado": "ok"},
               "ultima_lectura": "2020-06-01", "lecturas": 21})
    );
    assert_eq!(estado["fuentes"][1]["ultima_descarga"], Value::Null);
    assert_eq!(estado["apartadas"][0]["motivo"], "imposible");
    assert_eq!(
        estado["dudosas"],
        json!([{"clave": "UNA", "fecha": "2020-05-25", "fuente": "pct", "volumen": 90.0}])
    );
    assert_eq!(estado["discrepancias"], json!({"total": 1, "por_presa": {"UNA": 1}}));
}

#[tokio::test]
async fn errores_en_espanol() {
    let carpeta = Carpeta::new("errores");
    sembrar(&carpeta);
    let app = carpeta.app("2020-06-03");
    for (ruta, esperado) in [
        ("/api/presas/NADA", StatusCode::NOT_FOUND),
        ("/api/presas/NADA/serie.csv", StatusCode::NOT_FOUND),
        ("/api/ciudades/nada", StatusCode::NOT_FOUND),
        ("/api/nada", StatusCode::NOT_FOUND),
        ("/api/presas/UNA/serie?desde=ayer", StatusCode::BAD_REQUEST),
        ("/api/presas/UNA/serie?hasta=2020-02-30", StatusCode::BAD_REQUEST),
    ] {
        let (estado, _, cuerpo) = pedir(&app, ruta).await;
        assert_eq!(estado, esperado, "{ruta}");
        assert!(serde_json::from_slice::<Value>(&cuerpo).unwrap()["error"].is_string(), "{ruta}");
    }
}

#[tokio::test]
async fn sin_base_y_base_que_cambia() {
    let carpeta = Carpeta::new("cambia");
    fs::write(carpeta.0.join("web/index.html"), "hola").unwrap();
    let app = carpeta.app("2020-06-03");

    let (estado, _, cuerpo) = pedir(&app, "/api/presas").await;
    assert_eq!(estado, StatusCode::SERVICE_UNAVAILABLE);
    assert!(serde_json::from_slice::<Value>(&cuerpo).unwrap()["error"].is_string());
    assert_eq!(pedir(&app, "/").await.0, StatusCode::OK, "la web se sirve sin base");

    carpeta.base(esquema());
    assert_eq!(pedir(&app, "/api/presas").await.0, StatusCode::SERVICE_UNAVAILABLE, "base vacía");

    fs::remove_file(carpeta.0.join("batuc.db")).unwrap();
    sembrar(&carpeta);
    assert_eq!(leer(&app, "/api/presas/UNA").await["lecturas"], 22);

    thread::sleep(Duration::from_millis(20));
    carpeta.base("INSERT INTO lecturas VALUES ('UNA', '2020-06-02', 'sih', 80, 1, 0)");
    assert_eq!(leer(&app, "/api/presas/UNA").await["lectura"]["volumen"], 80.0);

    fs::write(carpeta.0.join("batuc.db"), "esto no es una base").unwrap();
    assert_eq!(leer(&app, "/api/presas/UNA").await["lecturas"], 23, "se conserva lo anterior");
}

#[tokio::test]
async fn archivos_web_y_cabeceras() {
    let carpeta = Carpeta::new("web");
    sembrar(&carpeta);
    let web = carpeta.0.join("web");
    for (ruta, texto) in [
        ("index.html", "inicio ".repeat(100).as_str()),
        ("404.html", "no está"),
        ("nucleo.wasm", "\0asm"),
        ("vendor/mapa.js", "x"),
        ("marca/logo.svg", "x"),
        ("escena/foto.webp", "x"),
        ("escena/escena.js", "x"),
    ] {
        let ruta = web.join(ruta);
        fs::create_dir_all(ruta.parent().unwrap_or(Path::new("."))).unwrap();
        fs::write(ruta, texto).unwrap();
    }
    let app = carpeta.app("2020-06-03");

    for (ruta, cache) in [
        ("/", "no-cache"),
        ("/escena/escena.js", "no-cache"),
        ("/vendor/mapa.js", "public, max-age=604800"),
        ("/marca/logo.svg", "public, max-age=604800"),
        ("/escena/foto.webp", "public, max-age=604800"),
        ("/api/presas", "no-cache"),
    ] {
        let (estado, cabeceras, _) = pedir(&app, ruta).await;
        assert_eq!(estado, StatusCode::OK, "{ruta}");
        assert_eq!(cabeceras[header::CACHE_CONTROL], cache, "{ruta}");
        assert!(
            cabeceras[header::CONTENT_SECURITY_POLICY].to_str().unwrap().starts_with("default-src 'self'")
        );
        assert_eq!(cabeceras[header::X_CONTENT_TYPE_OPTIONS], "nosniff");
        assert_eq!(cabeceras[header::REFERRER_POLICY], "strict-origin-when-cross-origin");
    }
    assert_eq!(pedir(&app, "/nucleo.wasm").await.1[header::CONTENT_TYPE], "application/wasm");
    for ruta in ["/no-existe", "/vendor/no-existe.js"] {
        let (estado, cabeceras, cuerpo) = pedir(&app, ruta).await;
        assert_eq!((estado, cuerpo), (StatusCode::NOT_FOUND, "no está".into()), "{ruta}");
        assert_eq!(cabeceras[header::CACHE_CONTROL], "no-cache");
    }
    for codigo in ["gzip", "br"] {
        let peticion = Request::get("/").header(header::ACCEPT_ENCODING, codigo).body(Body::empty()).unwrap();
        let respuesta = app.clone().oneshot(peticion).await.unwrap();
        assert_eq!(respuesta.headers()[header::CONTENT_ENCODING], codigo);
    }
}

#[tokio::test]
async fn proyeccion_con_y_sin_historia() {
    let carpeta = Carpeta::new("proyeccion");
    sembrar(&carpeta);
    // IRASO con 22 años de miércoles que suben y bajan.
    let mut sql = String::from(
        "INSERT INTO presas VALUES ('IRASO', 'Punta', 'P', 'M', 'R', 'Sola', 'RI', 100, 150, 28, -110,
           NULL, 'ficha');",
    );
    let inicio: NaiveDate = "1991-01-02".parse().unwrap();
    for semana in 0..1150 {
        let fecha = inicio + chrono::TimeDelta::weeks(semana);
        let volumen = 20 + semana * 37 % 61;
        sql += &format!("INSERT INTO lecturas VALUES ('IRASO', '{fecha}', 'sih', {volumen}, 1, 0);");
    }
    carpeta.base(&sql);
    let app = carpeta.app("2013-01-10");

    let punta = leer(&app, "/api/presas/IRASO/proyeccion").await;
    assert_eq!((&punta["publicada"], &punta["hoy"]), (&json!(false), &json!("2013-01-10")));
    assert_eq!(punta["motivo"], "En esta presa chica el nivel cambia demasiado para dar un rango útil");
    assert_eq!(punta["desde"]["porcentaje"], punta["desde"]["volumen"]);
    let [cuatro, doce] = punta["plazos"].as_array().unwrap().as_slice() else { panic!() };
    assert_eq!((&cuatro["semanas"], &doce["semanas"], &doce["rango"]), (&json!(4), &json!(12), &Value::Null));
    for campo in ["casos", "error_medio", "error_si_no_cambia", "acierto", "acierto_sin_estirar", "factor"] {
        assert!(cuatro["prueba"][campo].is_number(), "{campo}");
    }

    let corta = leer(&app, "/api/presas/UNA/proyeccion").await;
    assert_eq!((&corta["publicada"], &corta["plazos"]), (&json!(false), &json!([])));
    assert!(corta["motivo"].is_string());
    assert_eq!(leer(&app, "/api/presas/SOL/proyeccion").await["desde"], Value::Null);

    let todas = leer(&app, "/api/presas").await;
    let una = todas["presas"].as_array().unwrap().iter().find(|p| p["clave"] == "UNA").unwrap();
    assert_eq!((&una["proyeccion"], &una["cambios"]["semana"]["rapido"]), (&json!(false), &json!(false)));
    assert_eq!(pedir(&app, "/api/presas/NADA/proyeccion").await.0, StatusCode::NOT_FOUND);
}

#[tokio::test]
async fn reportes_sin_base() {
    let carpeta = Carpeta::new("reportes");
    let app = carpeta.app("2026-12-25");
    let (estado, _, cuerpo) = pedir(&app, "/api/reporte").await;
    assert_eq!(estado, StatusCode::NOT_FOUND);
    assert_eq!(
        serde_json::from_slice::<Value>(&cuerpo).unwrap(),
        json!({"error": "Todavía no se ha hecho ningún reporte."})
    );
    assert_eq!(pedir(&app, "/reportes/ultimo.pdf").await.0, StatusCode::NOT_FOUND);

    let reportes = carpeta.0.join("reportes");
    fs::create_dir_all(&reportes).unwrap();
    let anotado = json!({"fecha": "2026-12-24", "pdf": "/reportes/batuc-2026-12-24.pdf"});
    fs::write(reportes.join("ultimo.json"), anotado.to_string()).unwrap();
    // Todos existen en la carpeta: lo que decide es el nombre.
    for nombre in ["ultimo.pdf", "ultimo-1.webp", "batuc-2026-12-24.pdf", "batuc-2026-02-30.pdf", "otro.pdf"]
    {
        fs::write(reportes.join(nombre), "x").unwrap();
    }
    fs::write(carpeta.0.join("secreto.pdf"), "x").unwrap();

    let mut esperado = anotado.clone();
    esperado["dias"] = json!(1);
    assert_eq!(leer(&app, "/api/reporte").await, esperado);
    for (nombre, tipo) in [
        ("ultimo.pdf", "application/pdf"),
        ("ultimo-1.webp", "image/webp"),
        ("batuc-2026-12-24.pdf", "application/pdf"),
    ] {
        let (estado, cabeceras, cuerpo) = pedir(&app, &format!("/reportes/{nombre}")).await;
        assert_eq!((estado, cuerpo.as_slice()), (StatusCode::OK, &b"x"[..]), "{nombre}");
        assert_eq!(cabeceras[header::CONTENT_TYPE], tipo);
        assert_eq!(cabeceras[header::CACHE_CONTROL], "no-cache");
    }
    for nombre in [
        "ultimo-2.webp",
        "otro.pdf",
        "ultimo.json",
        "batuc-2026-02-30.pdf",
        "batuc-2026-1-5.pdf",
        "..%2fsecreto.pdf",
        "..%5csecreto.pdf",
        "%2e%2e%2fsecreto.pdf",
    ] {
        let estado = pedir(&app, &format!("/reportes/{nombre}")).await.0;
        assert_eq!(estado, StatusCode::NOT_FOUND, "{nombre}");
    }
}
