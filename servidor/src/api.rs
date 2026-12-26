//! Rutas y respuestas. Aquí no se calcula: todo número derivado sale de `nucleo`.

use std::{
    collections::{BTreeMap, HashMap},
    path::PathBuf,
    sync::Arc,
};

use axum::{
    Json, Router,
    extract::{FromRequestParts, Path, Query, Request, State},
    http::{HeaderName, HeaderValue, StatusCode, header, request::Parts},
    middleware::{self, Next},
    response::{IntoResponse, Response},
    routing::get,
};
use chrono::{NaiveDate, TimeDelta, Utc};
use nucleo::{Cambio, Frescura, Lectura, Normal, Plazo, Punto, proyeccion::Proyeccion};
use serde::Serialize;
use serde_json::{Map, Value, json};
use tower_http::{
    compression::CompressionLayer,
    services::{ServeDir, ServeFile},
    set_header::SetResponseHeaderLayer,
};

use crate::base::{Base, Datos, Ficha, Presa, Usuario};

const CSP: &str = "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; \
    style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; worker-src 'self' blob:; \
    connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'";

pub struct Config {
    /// Carpeta de `batuc.db`.
    pub datos: PathBuf,
    pub web: PathBuf,
    /// Fija la fecha de hoy, para las pruebas.
    pub hoy: Option<NaiveDate>,
}

struct Servicio {
    base: Base,
    reportes: PathBuf,
    hoy: Option<NaiveDate>,
}

impl Servicio {
    /// El día de hoy en Sonora (UTC-7), o el que fijaron las pruebas.
    fn hoy(&self) -> NaiveDate {
        self.hoy.unwrap_or_else(|| (Utc::now() - TimeDelta::hours(7)).date_naive())
    }
}

struct Error(StatusCode, &'static str);

impl IntoResponse for Error {
    fn into_response(self) -> Response {
        (self.0, Json(json!({ "error": self.1 }))).into_response()
    }
}

type Respuesta = Result<Response, Error>;

/// La base y el día de hoy (UTC-7) que le tocan a una petición.
struct Actual {
    datos: Arc<Datos>,
    hoy: NaiveDate,
}

impl FromRequestParts<Arc<Servicio>> for Actual {
    type Rejection = Error;

    async fn from_request_parts(_: &mut Parts, servicio: &Arc<Servicio>) -> Result<Self, Error> {
        let datos = servicio.base.datos().ok_or(Error(
            StatusCode::SERVICE_UNAVAILABLE,
            "Todavía no hay datos de las presas. Intenta de nuevo en unos minutos.",
        ))?;
        Ok(Self { datos, hoy: servicio.hoy() })
    }
}

impl Actual {
    fn presa(&self, clave: &str) -> Result<&Presa, Error> {
        self.datos
            .presas
            .iter()
            .find(|p| p.ficha.clave == clave)
            .ok_or(Error(StatusCode::NOT_FOUND, "No existe esa presa."))
    }

    fn resumen<'a>(&'a self, presa: &'a Presa) -> Resumen<'a> {
        let Presa { ficha, serie, origenes, proyeccion } = presa;
        let actual = serie.last().copied().zip(origenes.last());
        let lectura = actual.map(|(l, origen)| {
            let fuente = self.datos.fuentes.iter().find(|f| f.fuente == origen.fuente);
            UltimaLectura {
                fecha: l.fecha,
                volumen: l.volumen,
                porcentaje: nucleo::porcentaje(l.volumen, ficha.capacidad),
                fuente: &origen.fuente,
                fuente_nombre: fuente.map(|f| f.nombre.as_str()),
                fuente_url: fuente.map(|f| f.url.as_str()),
                reconstruida: fuente.is_some_and(|f| f.reconstruida),
                dudosa: origen.dudosa,
                frescura: nucleo::frescura(l.fecha, self.hoy),
            }
        });
        let cambio = |plazo| nucleo::cambio(serie, ficha.capacidad, actual?.0, plazo);
        let normal =
            lectura.as_ref().and_then(|l| nucleo::normal(serie, ficha.capacidad, l.fecha, l.porcentaje));
        let semana = cambio(Plazo::Semana).map(|cambio| CambioSemana {
            cambio,
            rapido: nucleo::es_rapido(serie, ficha.capacidad, cambio.puntos),
        });
        let cambios = Cambios { semana, mes: cambio(Plazo::Mes), anio: cambio(Plazo::Anio) };
        Resumen { ficha, lectura, cambios, normal, proyeccion: proyeccion.publicada }
    }
}

#[derive(Serialize)]
struct UltimaLectura<'a> {
    fecha: NaiveDate,
    volumen: f64,
    porcentaje: f64,
    fuente: &'a str,
    fuente_nombre: Option<&'a str>,
    fuente_url: Option<&'a str>,
    reconstruida: bool,
    dudosa: bool,
    #[serde(flatten)]
    frescura: Frescura,
}

#[derive(Serialize)]
struct CambioSemana {
    #[serde(flatten)]
    cambio: Cambio,
    rapido: bool,
}

#[derive(Serialize)]
struct Cambios {
    semana: Option<CambioSemana>,
    mes: Option<Cambio>,
    anio: Option<Cambio>,
}

#[derive(Serialize)]
struct Resumen<'a> {
    #[serde(flatten)]
    ficha: &'a Ficha,
    lectura: Option<UltimaLectura<'a>>,
    cambios: Cambios,
    normal: Option<Normal>,
    /// Si hay proyección publicada.
    proyeccion: bool,
}

#[derive(Serialize)]
struct Detalle<'a> {
    #[serde(flatten)]
    resumen: Resumen<'a>,
    banda: Vec<Punto>,
    usuarios: Vec<&'a Usuario>,
    lecturas: usize,
    primera: Option<NaiveDate>,
    anios: Vec<Value>,
}

/// Del año de la última lectura hacia atrás, hasta el primero que tiene una para esa fecha.
fn anios(Presa { ficha, serie, .. }: &Presa) -> Vec<Value> {
    let por_anio = serie.last().map(|u| nucleo::por_anio(serie, u.fecha)).unwrap_or_default();
    let mut anios: Vec<_> = por_anio
        .into_iter()
        .skip_while(|(_, lectura)| lectura.is_none())
        .map(|(anio, l)| {
            json!({
                "anio": anio,
                "fecha": l.map(|l| l.fecha),
                "volumen": l.map(|l| l.volumen),
                "porcentaje": l.map(|l| nucleo::porcentaje(l.volumen, ficha.capacidad)),
            })
        })
        .collect();
    anios.reverse();
    anios
}

async fn presas(actual: Actual) -> Response {
    let presas: Vec<_> = actual.datos.presas.iter().map(|p| actual.resumen(p)).collect();
    Json(json!({ "hoy": actual.hoy, "presas": presas })).into_response()
}

async fn presa(actual: Actual, Path(clave): Path<String>) -> Respuesta {
    let presa = actual.presa(&clave)?;
    let detalle = Detalle {
        resumen: actual.resumen(presa),
        banda: nucleo::banda(&presa.serie, presa.ficha.capacidad),
        usuarios: actual.datos.usuarios.iter().filter(|u| u.presa.as_ref() == Some(&clave)).collect(),
        lecturas: presa.serie.len(),
        primera: presa.serie.first().map(|l| l.fecha),
        anios: anios(presa),
    };
    Ok(Json(detalle).into_response())
}

#[derive(Serialize)]
struct Desde {
    fecha: NaiveDate,
    volumen: f64,
    porcentaje: f64,
}

#[derive(Serialize)]
struct RespuestaProyeccion<'a> {
    clave: &'a str,
    nombre: &'a str,
    hoy: NaiveDate,
    desde: Option<Desde>,
    #[serde(flatten)]
    proyeccion: &'a Proyeccion,
}

async fn proyeccion(actual: Actual, Path(clave): Path<String>) -> Respuesta {
    let Presa { ficha, serie, proyeccion, .. } = actual.presa(&clave)?;
    let desde = serie.last().map(|&Lectura { fecha, volumen }| Desde {
        fecha,
        volumen,
        porcentaje: nucleo::porcentaje(volumen, ficha.capacidad),
    });
    let respuesta =
        RespuestaProyeccion { clave: &clave, nombre: &ficha.nombre, hoy: actual.hoy, desde, proyeccion };
    Ok(Json(respuesta).into_response())
}

fn milesimas(x: f64) -> f64 {
    (x * 1000.0).round() / 1000.0
}

fn fecha(consulta: &HashMap<String, String>, nombre: &str) -> Result<Option<NaiveDate>, Error> {
    consulta
        .get(nombre)
        .map(|texto| texto.parse())
        .transpose()
        .map_err(|_| Error(StatusCode::BAD_REQUEST, "La fecha no se entiende. Escríbela como AAAA-MM-DD."))
}

async fn serie(
    actual: Actual,
    Path(clave): Path<String>,
    Query(consulta): Query<HashMap<String, String>>,
) -> Respuesta {
    let presa = actual.presa(&clave)?;
    let desde = fecha(&consulta, "desde")?.or(NaiveDate::from_ymd_opt(1991, 1, 1));
    let hasta = fecha(&consulta, "hasta")?;
    let lecturas: Vec<_> = presa
        .serie
        .iter()
        .zip(&presa.origenes)
        .filter(|(l, _)| desde.is_none_or(|d| l.fecha >= d) && hasta.is_none_or(|h| l.fecha <= h))
        .map(|(l, origen)| {
            json!({
                "fecha": l.fecha,
                "volumen": milesimas(l.volumen),
                "porcentaje": milesimas(nucleo::porcentaje(l.volumen, presa.ficha.capacidad)),
                "fuente": origen.fuente,
                "dudosa": origen.dudosa,
            })
        })
        .collect();
    let Ficha { nombre, capacidad, .. } = &presa.ficha;
    Ok(Json(json!({ "clave": clave, "nombre": nombre, "capacidad": capacidad, "lecturas": lecturas }))
        .into_response())
}

fn campo(texto: &str) -> String {
    if texto.contains([',', '"', '\n']) {
        format!("\"{}\"", texto.replace('"', "\"\""))
    } else {
        texto.into()
    }
}

async fn serie_csv(actual: Actual, Path(clave): Path<String>) -> Respuesta {
    let Presa { ficha, serie, origenes, .. } = actual.presa(&clave)?;
    let mut csv = String::from(
        "\u{feff}presa,clave,fecha,volumen_hm3,porcentaje,capacidad_hm3,fuente,\
         volumen_reconstruido,lectura_dudosa\r\n",
    );
    let si_no = |v| if v { "sí" } else { "no" };
    for (&Lectura { fecha, volumen }, origen) in serie.iter().zip(origenes) {
        let fuente = actual.datos.fuentes.iter().find(|f| f.fuente == origen.fuente);
        csv += &format!(
            "{},{clave},{fecha},{:.3},{:.3},{},{},{},{}\r\n",
            campo(&ficha.nombre),
            volumen,
            nucleo::porcentaje(volumen, ficha.capacidad),
            ficha.capacidad,
            campo(fuente.map_or(&origen.fuente, |f| &f.nombre)),
            si_no(fuente.is_some_and(|f| f.reconstruida)),
            si_no(origen.dudosa),
        );
    }
    let ultima = serie.last().map_or_else(String::new, |l| format!("-{}", l.fecha));
    let cabeceras = [
        (header::CONTENT_TYPE, "text/csv; charset=utf-8".to_owned()),
        (header::CONTENT_DISPOSITION, format!("attachment; filename=\"batuc-{clave}{ultima}.csv\"")),
    ];
    Ok((cabeceras, csv).into_response())
}

/// El total de las presas de una cuenca, o de todas si no se dice cuál.
fn total<'a>(datos: &'a Datos, cuenca: Option<&str>) -> Option<nucleo::Total<'a>> {
    let grupo: Vec<_> = datos
        .presas
        .iter()
        .filter(|p| cuenca.is_none_or(|c| p.ficha.cuenca == c))
        .map(|p| nucleo::Presa { clave: &p.ficha.clave, capacidad: p.ficha.capacidad, serie: &p.serie })
        .collect();
    nucleo::total(&grupo)
}

#[derive(Serialize)]
struct Cuenca<'a> {
    nombre: &'a str,
    #[serde(flatten)]
    total: nucleo::Total<'a>,
}

async fn cuencas(Actual { datos, hoy }: Actual) -> Response {
    let mut nombres: Vec<&str> = Vec::new();
    for p in &datos.presas {
        if !nombres.contains(&p.ficha.cuenca.as_str()) {
            nombres.push(&p.ficha.cuenca);
        }
    }
    let cuencas: Vec<_> = nombres
        .into_iter()
        .filter_map(|nombre| Some(Cuenca { nombre, total: total(&datos, Some(nombre))? }))
        .collect();
    Json(json!({ "hoy": hoy, "estado": total(&datos, None), "cuencas": cuencas })).into_response()
}

async fn ciudades(Actual { datos, .. }: Actual) -> Response {
    let mut vistas: Vec<&str> = Vec::new();
    let mut lista = Vec::new();
    for u in &datos.usuarios {
        if !vistas.contains(&u.usuario.as_str()) {
            vistas.push(&u.usuario);
            lista.push(json!({ "id": u.usuario, "nombre": u.nombre, "tipo": u.tipo }));
        }
    }
    Json(lista).into_response()
}

async fn ciudad(actual: Actual, Path(id): Path<String>) -> Respuesta {
    let suyos: Vec<&Usuario> = actual.datos.usuarios.iter().filter(|u| u.usuario == id).collect();
    let Usuario { nombre, tipo, .. } =
        *suyos.first().ok_or(Error(StatusCode::NOT_FOUND, "No existe esa ciudad."))?;
    // Un origen puede juntar varias presas (un sistema): va una entrada por cada una.
    let mut grupos: Vec<Vec<&Usuario>> = Vec::new();
    for u in suyos.iter().copied() {
        match grupos.iter_mut().find(|g| (&g[0].origen, &g[0].presa) == (&u.origen, &u.presa)) {
            Some(grupo) => grupo.push(u),
            None => grupos.push(vec![u]),
        }
    }
    let fuentes: Vec<_> = grupos
        .iter()
        .map(|grupo| {
            let presa = grupo[0].presa.as_deref().and_then(|clave| actual.presa(clave).ok());
            let dichos: Vec<_> = grupo
                .iter()
                .map(|u| {
                    json!({ "parte": u.parte, "nota": u.nota, "quien": u.quien, "fecha": u.fecha, "url": u.url })
                })
                .collect();
            json!({ "origen": grupo[0].origen, "presa": presa.map(|p| actual.resumen(p)), "dichos": dichos })
        })
        .collect();
    let ciudad = json!({ "id": id, "nombre": nombre, "tipo": tipo, "hoy": actual.hoy, "fuentes": fuentes });
    Ok(Json(ciudad).into_response())
}

async fn estado(Actual { datos, hoy }: Actual) -> Response {
    let ultima = datos.presas.iter().filter_map(|p| p.serie.last()).map(|l| l.fecha).max();
    let dudosas: Vec<_> = datos
        .presas
        .iter()
        .flat_map(|p| {
            p.serie.iter().zip(&p.origenes).filter(|(_, o)| o.dudosa).map(|(l, o)| {
                json!({ "clave": p.ficha.clave, "fecha": l.fecha, "fuente": o.fuente, "volumen": l.volumen })
            })
        })
        .collect();
    let por_presa: &BTreeMap<_, _> = &datos.discrepancias;
    Json(json!({
        "hoy": hoy,
        "ultima_lectura": ultima,
        "fuentes": datos.fuentes,
        "apartadas": datos.apartadas,
        "dudosas": dudosas,
        "discrepancias": { "total": por_presa.values().sum::<i64>(), "por_presa": por_presa },
    }))
    .into_response()
}

/// Todo se revalida, menos lo que casi nunca cambia: librerías, fotos de la escena y marca.
async fn cache(peticion: Request, siguiente: Next) -> Response {
    let ruta = peticion.uri().path();
    let fija = ruta.starts_with("/vendor/")
        || ruta.starts_with("/marca/")
        || (ruta.starts_with("/escena/") && ruta.ends_with(".webp"));
    let mut respuesta = siguiente.run(peticion).await;
    let estado = respuesta.status();
    let valor = if fija && (estado.is_success() || estado == StatusCode::NOT_MODIFIED) {
        "public, max-age=604800"
    } else {
        "no-cache"
    };
    respuesta.headers_mut().insert(header::CACHE_CONTROL, HeaderValue::from_static(valor));
    respuesta
}

/// Solo los nombres que escribe el reporte; así nadie puede pedir otra cosa de la carpeta.
fn es_de_reporte(archivo: &str) -> bool {
    let fechado = archivo.strip_prefix("batuc-").and_then(|resto| resto.strip_suffix(".pdf"));
    matches!(archivo, "ultimo.pdf" | "ultimo-1.webp" | "ultimo-2.webp")
        || fechado.is_some_and(|f| f.parse::<NaiveDate>().is_ok_and(|d| d.to_string() == f))
}

async fn reporte_archivo(State(servicio): State<Arc<Servicio>>, Path(archivo): Path<String>) -> Respuesta {
    let falta = Error(StatusCode::NOT_FOUND, "No existe ese reporte.");
    if !es_de_reporte(&archivo) {
        return Err(falta);
    }
    let contenido = tokio::fs::read(servicio.reportes.join(&archivo)).await.map_err(|_| falta)?;
    let tipo = if archivo.ends_with(".pdf") { "application/pdf" } else { "image/webp" };
    Ok(([(header::CONTENT_TYPE, tipo)], contenido).into_response())
}

/// Lo que dejó anotado el último reporte y hace cuántos días fue; no necesita la base.
async fn reporte(State(servicio): State<Arc<Servicio>>) -> Respuesta {
    let contenido = tokio::fs::read(servicio.reportes.join("ultimo.json")).await.ok();
    let mut anotado: Map<String, Value> = contenido
        .and_then(|c| serde_json::from_slice(&c).ok())
        .ok_or(Error(StatusCode::NOT_FOUND, "Todavía no se ha hecho ningún reporte."))?;
    let fecha = anotado.get("fecha").and_then(|f| f.as_str()?.parse().ok());
    anotado.insert("dias".into(), json!(fecha.map(|f| nucleo::frescura(f, servicio.hoy()).dias)));
    Ok(Json(anotado).into_response())
}

fn cabecera(nombre: HeaderName, valor: &'static str) -> SetResponseHeaderLayer<HeaderValue> {
    SetResponseHeaderLayer::overriding(nombre, HeaderValue::from_static(valor))
}

pub fn app(config: Config) -> Router {
    let servicio = Arc::new(Servicio {
        base: Base::new(config.datos.join("batuc.db")),
        reportes: config.datos.join("reportes"),
        hoy: config.hoy,
    });
    servicio.base.datos();
    let api = Router::new()
        .route("/presas", get(presas))
        .route("/presas/{clave}", get(presa))
        .route("/presas/{clave}/serie", get(serie))
        .route("/presas/{clave}/serie.csv", get(serie_csv))
        .route("/presas/{clave}/proyeccion", get(proyeccion))
        .route("/cuencas", get(cuencas))
        .route("/ciudades", get(ciudades))
        .route("/ciudades/{id}", get(ciudad))
        .route("/estado", get(estado))
        .route("/reporte", get(reporte))
        .fallback(async || Error(StatusCode::NOT_FOUND, "No existe esa dirección."))
        .with_state(servicio.clone());
    let reportes = Router::new().route("/reportes/{archivo}", get(reporte_archivo)).with_state(servicio);
    let paginas = ServeDir::new(&config.web).not_found_service(ServeFile::new(config.web.join("404.html")));
    Router::new()
        .nest("/api", api)
        .merge(reportes)
        .fallback_service(paginas)
        .layer(middleware::from_fn(cache))
        .layer(cabecera(header::CONTENT_SECURITY_POLICY, CSP))
        .layer(cabecera(header::X_CONTENT_TYPE_OPTIONS, "nosniff"))
        .layer(cabecera(header::REFERRER_POLICY, "strict-origin-when-cross-origin"))
        .layer(CompressionLayer::new())
}
