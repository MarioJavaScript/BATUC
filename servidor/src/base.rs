//! Lectura de SQLite: toda la base en memoria, releída cuando el archivo cambia.

use std::{
    collections::BTreeMap,
    fs,
    path::PathBuf,
    sync::{Arc, Mutex, PoisonError},
    time::{Duration, Instant, SystemTime},
};

use chrono::NaiveDate;
use nucleo::{
    Lectura,
    proyeccion::{Proyeccion, proyectar},
};
use rusqlite::{Connection, OpenFlags, Result, Row};
use serde::Serialize;

/// Presas en las que no se muestra proyección aunque pasen la regla (D22b), con el motivo que se ve.
const SIN_PROYECCION: [(&str, &str); 1] =
    [("IRASO", "En esta presa chica el nivel cambia demasiado para dar un rango útil")];

#[derive(Serialize)]
pub struct Ficha {
    pub clave: String,
    pub nombre: String,
    pub nombre_oficial: String,
    pub municipio: String,
    pub rio: String,
    pub cuenca: String,
    pub usos: Vec<String>,
    pub capacidad: f64,
    pub capacidad_maxima: f64,
    pub fuente_ficha: String,
    pub latitud: f64,
    pub longitud: f64,
    pub inicio: Option<i32>,
}

/// De dónde salió la lectura que ocupa el mismo lugar en la serie.
pub struct Origen {
    pub fuente: String,
    pub dudosa: bool,
}

pub struct Presa {
    pub ficha: Ficha,
    pub serie: Vec<Lectura>,
    pub origenes: Vec<Origen>,
    pub proyeccion: Proyeccion,
}

#[derive(Serialize)]
pub struct Descarga {
    pub hora: String,
    pub resultado: String,
}

#[derive(Serialize)]
pub struct Fuente {
    pub fuente: String,
    pub nombre: String,
    pub url: String,
    #[serde(skip)]
    pub reconstruida: bool,
    pub ultima_descarga: Option<Descarga>,
    pub ultima_lectura: Option<NaiveDate>,
    pub lecturas: i64,
}

/// Un renglón del catálogo de usuarios del agua.
#[derive(Serialize)]
pub struct Usuario {
    pub usuario: String,
    pub nombre: String,
    pub tipo: String,
    pub origen: String,
    #[serde(skip)]
    pub presa: Option<String>,
    pub parte: String,
    pub nota: Option<String>,
    pub quien: String,
    /// Tal como la da la fuente: a veces solo el año.
    pub fecha: String,
    pub url: String,
}

#[derive(Serialize)]
pub struct Apartada {
    pub clave: String,
    pub fecha: NaiveDate,
    pub fuente: String,
    pub volumen: f64,
    pub motivo: String,
}

pub struct Datos {
    /// De mayor a menor capacidad.
    pub presas: Vec<Presa>,
    pub fuentes: Vec<Fuente>,
    pub usuarios: Vec<Usuario>,
    pub apartadas: Vec<Apartada>,
    pub discrepancias: BTreeMap<String, i64>,
}

fn filas<T>(db: &Connection, sql: &str, leer: impl FnMut(&Row) -> Result<T>) -> Result<Vec<T>> {
    db.prepare(sql)?.query_map([], leer)?.collect()
}

fn uso(clave: &str) -> &str {
    match clave {
        "AP" => "Abastecer a la población",
        "RI" => "Riego",
        "GH" => "Generar electricidad",
        "CA" => "Controlar crecidas",
        otro => otro,
    }
}

fn leer(ruta: &PathBuf) -> Result<Datos> {
    let conexion = Connection::open_with_flags(ruta, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
    conexion.busy_timeout(Duration::from_millis(100))?;
    // Una sola transacción para que todo sea de la misma versión de la base.
    let db = conexion.unchecked_transaction()?;

    let mut presas = filas(&db, "SELECT * FROM presas ORDER BY capacidad DESC", |f| {
        let ficha = Ficha {
            clave: f.get("clave")?,
            nombre: f.get("nombre")?,
            nombre_oficial: f.get("nombre_oficial")?,
            municipio: f.get("municipio")?,
            rio: f.get("rio")?,
            cuenca: f.get("cuenca")?,
            usos: f.get::<_, String>("usos")?.split('/').map(|u| uso(u).into()).collect(),
            capacidad: f.get("capacidad")?,
            capacidad_maxima: f.get("capacidad_maxima")?,
            fuente_ficha: f.get("fuente_ficha")?,
            latitud: f.get("latitud")?,
            longitud: f.get("longitud")?,
            inicio: f.get("inicio")?,
        };
        let proyeccion = Proyeccion { publicada: false, motivo: None, plazos: Vec::new() };
        Ok(Presa { ficha, serie: Vec::new(), origenes: Vec::new(), proyeccion })
    })?;

    let mut consulta =
        db.prepare("SELECT fecha, volumen, fuente, dudosa FROM serie WHERE clave = ? ORDER BY fecha")?;
    for presa in &mut presas {
        let mut renglones = consulta.query([&presa.ficha.clave])?;
        while let Some(f) = renglones.next()? {
            presa.serie.push(Lectura { fecha: f.get(0)?, volumen: f.get(1)? });
            presa.origenes.push(Origen { fuente: f.get(2)?, dudosa: f.get(3)? });
        }
    }
    drop(consulta);
    // La prueba con el pasado es lo caro: se hace aquí, una vez por cada versión de la base.
    for Presa { ficha, serie, proyeccion, .. } in &mut presas {
        *proyeccion = proyectar(serie, ficha.capacidad, ficha.capacidad_maxima);
        if let Some((_, motivo)) = SIN_PROYECCION.iter().find(|s| s.0 == ficha.clave) {
            proyeccion.retirar((*motivo).into());
        }
    }

    let fuentes = filas(
        &db,
        "SELECT f.*, d.hora, d.resultado,
           (SELECT MAX(fecha) FROM lecturas WHERE fuente = f.fuente) AS ultima,
           (SELECT COUNT(*) FROM lecturas WHERE fuente = f.fuente) AS cuantas
         FROM fuentes f LEFT JOIN descargas d
           ON d.id = (SELECT MAX(id) FROM descargas WHERE fuente = f.fuente)
         ORDER BY f.prioridad",
        |f| {
            let hora: Option<String> = f.get("hora")?;
            Ok(Fuente {
                fuente: f.get("fuente")?,
                nombre: f.get("nombre")?,
                url: f.get("url")?,
                reconstruida: f.get("reconstruida")?,
                ultima_descarga: match hora {
                    Some(hora) => Some(Descarga { hora, resultado: f.get("resultado")? }),
                    None => None,
                },
                ultima_lectura: f.get("ultima")?,
                lecturas: f.get("cuantas")?,
            })
        },
    )?;
    let usuarios = filas(&db, "SELECT * FROM usuarios ORDER BY rowid", |f| {
        Ok(Usuario {
            usuario: f.get("usuario")?,
            nombre: f.get("nombre")?,
            tipo: f.get("tipo")?,
            origen: f.get("origen")?,
            presa: f.get("presa")?,
            parte: f.get("parte")?,
            nota: f.get("nota")?,
            quien: f.get("quien")?,
            fecha: f.get("fecha")?,
            url: f.get("url")?,
        })
    })?;
    let apartadas = filas(&db, "SELECT * FROM apartadas ORDER BY clave, fecha, fuente", |f| {
        Ok(Apartada {
            clave: f.get("clave")?,
            fecha: f.get("fecha")?,
            fuente: f.get("fuente")?,
            volumen: f.get("volumen")?,
            motivo: f.get("motivo")?,
        })
    })?;
    let discrepancias =
        filas(&db, "SELECT clave, COUNT(*) FROM cotejo GROUP BY clave", |f| Ok((f.get(0)?, f.get(1)?)))?;

    Ok(Datos { presas, fuentes, usuarios, apartadas, discrepancias: discrepancias.into_iter().collect() })
}

type Sello = (SystemTime, u64);

pub struct Base {
    ruta: PathBuf,
    cache: Mutex<Option<(Sello, Arc<Datos>)>>,
}

impl Base {
    pub fn new(ruta: PathBuf) -> Self {
        Self { ruta, cache: Mutex::new(None) }
    }

    /// Lo último que se pudo leer. Si ahora no se puede, se intenta en la siguiente petición.
    pub fn datos(&self) -> Option<Arc<Datos>> {
        let sello = fs::metadata(&self.ruta).and_then(|m| Ok((m.modified()?, m.len()))).ok();
        let mut cache = self.cache.lock().unwrap_or_else(PoisonError::into_inner);
        if let Some(sello) = sello
            && cache.as_ref().is_none_or(|(anterior, _)| *anterior != sello)
        {
            let inicio = Instant::now();
            match leer(&self.ruta) {
                Ok(datos) if !datos.presas.is_empty() => {
                    println!("Base leída en {:.1?}", inicio.elapsed());
                    *cache = Some((sello, Arc::new(datos)));
                }
                Ok(_) => {} // recién creada: la ingesta todavía no guarda nada
                Err(error) => eprintln!("No se pudo leer la base: {error}"),
            }
        }
        cache.as_ref().map(|(_, datos)| datos.clone())
    }
}
