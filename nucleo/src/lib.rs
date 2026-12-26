//! Cálculos de BATUC: puros, sin red, sin base y sin reloj.
//!
//! Las series van ordenadas por fecha y sin repetidos; su frecuencia no es pareja.

use chrono::{Datelike, NaiveDate, TimeDelta, Weekday};
use serde::Serialize;

pub mod proyeccion;
#[cfg(any(target_arch = "wasm32", test))]
pub mod wasm;

#[cfg(test)]
mod pruebas;

const PRIMER_ANIO: i32 = 1991;
const MINIMO_ANIOS: usize = 5;
const ANIOS_PARA_TOTALES: usize = 20;
/// Días de diferencia que se aceptan al buscar "la misma fecha" y para sumar presas.
const TOLERANCIA: i64 = 7;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Lectura {
    pub fecha: NaiveDate,
    pub volumen: f64,
}

pub fn porcentaje(volumen: f64, capacidad: f64) -> f64 {
    100.0 * volumen / capacidad
}

/// La lectura más cercana a `fecha` dentro de la tolerancia en días; si empatan, la anterior.
pub fn cercana(serie: &[Lectura], fecha: NaiveDate, tolerancia: i64) -> Option<&Lectura> {
    let i = serie.partition_point(|l| l.fecha < fecha);
    serie[i.saturating_sub(1)..serie.len().min(i + 1)]
        .iter()
        .map(|l| ((l.fecha - fecha).num_days().abs(), l))
        .filter(|(dias, _)| *dias <= tolerancia)
        .min_by_key(|(dias, _)| *dias)
        .map(|(_, l)| l)
}

/// El mismo día y mes en otro año; el 29 de febrero pasa a 28.
pub fn mismo_dia(fecha: NaiveDate, anio: i32) -> Option<NaiveDate> {
    fecha.with_year(anio).or_else(|| fecha.pred_opt()?.with_year(anio))
}

/// Interpolación lineal, como la de numpy. `ordenados` no puede estar vacío y `p` va de 0 a 100.
pub fn percentil(ordenados: &[f64], p: f64) -> f64 {
    let posicion = (ordenados.len() - 1) as f64 * p / 100.0;
    let i = posicion as usize;
    let siguiente = ordenados[(i + 1).min(ordenados.len() - 1)];
    ordenados[i] + (posicion - i as f64) * (siguiente - ordenados[i])
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Clase {
    MuyPorDebajo,
    PorDebajo,
    Dentro,
    PorEncima,
    MuyPorEncima,
}

impl Clase {
    pub fn texto(self) -> &'static str {
        match self {
            Self::MuyPorDebajo => "Muy por debajo de lo normal",
            Self::PorDebajo => "Por debajo de lo normal",
            Self::Dentro => "Dentro de lo normal",
            Self::PorEncima => "Por encima de lo normal",
            Self::MuyPorEncima => "Muy por encima de lo normal",
        }
    }
}

/// En porcentaje de la capacidad.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct Percentiles {
    pub p10: f64,
    pub p25: f64,
    pub mediana: f64,
    pub p75: f64,
    pub p90: f64,
}

impl Percentiles {
    fn de(ordenados: &[f64]) -> Self {
        let p = |p| percentil(ordenados, p);
        Self { p10: p(10.0), p25: p(25.0), mediana: p(50.0), p75: p(75.0), p90: p(90.0) }
    }

    fn clase(&self, nivel: f64) -> Clase {
        match nivel {
            n if n < self.p10 => Clase::MuyPorDebajo,
            n if n < self.p25 => Clase::PorDebajo,
            n if n <= self.p75 => Clase::Dentro,
            n if n <= self.p90 => Clase::PorEncima,
            _ => Clase::MuyPorEncima,
        }
    }
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Normal {
    pub anios: usize,
    /// Primer año usado.
    pub desde: i32,
    #[serde(flatten)]
    pub percentiles: Percentiles,
    /// En cuántos de esos años había menos agua que ahora.
    pub con_menos: usize,
    pub clase: Clase,
    pub texto: &'static str,
}

/// Por cada año anterior al de `hoy`: qué porcentaje tenían juntas las presas `(serie, capacidad)`
/// el día y mes de `dia`, con lecturas anteriores a `hoy`. Si a una le falta, ese año no cuenta.
fn historia(presas: &[(&[Lectura], f64)], dia: NaiveDate, hoy: NaiveDate) -> Vec<(i32, f64)> {
    let capacidad: f64 = presas.iter().map(|p| p.1).sum();
    (PRIMER_ANIO..hoy.year())
        .filter_map(|anio| {
            let objetivo = mismo_dia(dia, anio)?;
            let volumen: Option<f64> = presas
                .iter()
                .map(|(serie, _)| {
                    let antes = &serie[..serie.partition_point(|l| l.fecha < hoy)];
                    cercana(antes, objetivo, TOLERANCIA).map(|l| l.volumen)
                })
                .sum();
            Some((anio, porcentaje(volumen?, capacidad)))
        })
        .collect()
}

fn resumir(historia: &[(i32, f64)], nivel: f64) -> Option<Normal> {
    if historia.len() < MINIMO_ANIOS {
        return None;
    }
    let mut valores: Vec<f64> = historia.iter().map(|h| h.1).collect();
    valores.sort_by(f64::total_cmp);
    let percentiles = Percentiles::de(&valores);
    let clase = percentiles.clase(nivel);
    Some(Normal {
        anios: valores.len(),
        desde: historia[0].0,
        percentiles,
        con_menos: valores.partition_point(|v| *v < nivel),
        clase,
        texto: clase.texto(),
    })
}

/// Lo normal para `fecha` (D11 y D12); `nivel` es el porcentaje que se compara.
pub fn normal(serie: &[Lectura], capacidad: f64, fecha: NaiveDate, nivel: f64) -> Option<Normal> {
    resumir(&historia(&[(serie, capacidad)], fecha, fecha), nivel)
}

/// La lectura que representa cada año hasta el de `fecha`: la más cercana a su mismo día y mes, sin
/// contar las posteriores a `fecha` (D29).
pub fn por_anio(serie: &[Lectura], fecha: NaiveDate) -> Vec<(i32, Option<Lectura>)> {
    let hasta = &serie[..serie.partition_point(|l| l.fecha <= fecha)];
    (PRIMER_ANIO..=fecha.year())
        .map(|anio| (anio, mismo_dia(fecha, anio).and_then(|d| cercana(hasta, d, TOLERANCIA)).copied()))
        .collect()
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Punto {
    pub fecha: NaiveDate,
    #[serde(flatten)]
    pub percentiles: Percentiles,
}

/// Lo normal semana a semana, de 52 antes de la última lectura a 12 después, siempre con los
/// años anteriores al de esa lectura.
pub fn banda(serie: &[Lectura], capacidad: f64) -> Vec<Punto> {
    let Some(ultima) = serie.last() else {
        return Vec::new();
    };
    (-52..=12)
        .filter_map(|semana| {
            let fecha = ultima.fecha + TimeDelta::weeks(semana);
            let normal = resumir(&historia(&[(serie, capacidad)], fecha, ultima.fecha), 0.0)?;
            Some(Punto { fecha, percentiles: normal.percentiles })
        })
        .collect()
}

#[derive(Clone, Copy, Debug)]
pub enum Plazo {
    Semana,
    Mes,
    Anio,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct Cambio {
    /// Fecha de la lectura contra la que se comparó.
    pub fecha: NaiveDate,
    pub volumen: f64,
    pub puntos: f64,
}

/// Cuánto cambió `actual` en el plazo (D13).
pub fn cambio(serie: &[Lectura], capacidad: f64, actual: Lectura, plazo: Plazo) -> Option<Cambio> {
    let fecha = actual.fecha;
    let (objetivo, tolerancia) = match plazo {
        Plazo::Semana => (fecha - TimeDelta::days(7), 3),
        Plazo::Mes => (fecha - TimeDelta::days(30), TOLERANCIA),
        Plazo::Anio => (mismo_dia(fecha, fecha.year() - 1)?, TOLERANCIA),
    };
    let antes = cercana(serie, objetivo, tolerancia)?;
    let volumen = actual.volumen - antes.volumen;
    Some(Cambio { fecha: antes.fecha, volumen, puntos: porcentaje(volumen, capacidad) })
}

/// Si un cambio semanal de `puntos` es más rápido de lo que la presa acostumbra (D24): mayor que el
/// percentil 95 de sus cambios de miércoles a miércoles desde 1991 y de al menos 2 puntos.
pub fn es_rapido(serie: &[Lectura], capacidad: f64, puntos: f64) -> bool {
    let desde_1991 = |l: &&Lectura| l.fecha.year() >= PRIMER_ANIO;
    let mut cambios: Vec<f64> = serie
        .iter()
        .filter(|l| l.fecha.weekday() == Weekday::Wed)
        .filter(desde_1991)
        .filter_map(|l| {
            let antes = cercana(serie, l.fecha - TimeDelta::weeks(1), 0).filter(desde_1991)?;
            Some(porcentaje(l.volumen - antes.volumen, capacidad).abs())
        })
        .collect();
    cambios.sort_by(f64::total_cmp);
    !cambios.is_empty() && puntos.abs() >= 2.0 && puntos.abs() > percentil(&cambios, 95.0)
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Aviso {
    AlDia,
    Amarillo,
    Rojo,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct Frescura {
    pub dias: i64,
    pub aviso: Aviso,
}

/// Qué tan vieja es una lectura (D15).
pub fn frescura(fecha: NaiveDate, hoy: NaiveDate) -> Frescura {
    let dias = (hoy - fecha).num_days();
    let aviso = match dias {
        8.. => Aviso::Rojo,
        4.. => Aviso::Amarillo,
        _ => Aviso::AlDia,
    };
    Frescura { dias, aviso }
}

#[derive(Clone, Copy, Debug)]
pub struct Presa<'a> {
    pub clave: &'a str,
    pub capacidad: f64,
    pub serie: &'a [Lectura],
}

#[derive(Debug, Serialize)]
pub struct CambioTotal<'a> {
    pub volumen: f64,
    pub puntos: f64,
    pub claves: Vec<&'a str>,
}

#[derive(Debug, Serialize)]
pub struct NormalTotal<'a> {
    #[serde(flatten)]
    pub normal: Normal,
    /// El nivel de hoy solo con las presas comparadas.
    pub porcentaje: f64,
    pub claves: Vec<&'a str>,
}

#[derive(Debug, Serialize)]
pub struct Total<'a> {
    pub volumen: f64,
    pub capacidad: f64,
    pub porcentaje: f64,
    pub claves: Vec<&'a str>,
    pub fuera: Vec<&'a str>,
    pub fecha_mas_vieja: NaiveDate,
    pub fecha_mas_nueva: NaiveDate,
    pub semana: Option<CambioTotal<'a>>,
    pub normal: Option<NormalTotal<'a>>,
}

/// Suma de un grupo de presas (D14). `None` si ninguna tiene lecturas.
pub fn total<'a>(presas: &[Presa<'a>]) -> Option<Total<'a>> {
    let nueva = presas.iter().filter_map(|p| p.serie.last()).map(|l| l.fecha).max()?;
    let (mut dentro, mut fuera) = (Vec::new(), Vec::new());
    for presa in presas {
        match presa.serie.last() {
            Some(l) if (nueva - l.fecha).num_days() <= TOLERANCIA => dentro.push((presa, *l)),
            _ => fuera.push(presa.clave),
        }
    }
    let volumen: f64 = dentro.iter().map(|(_, l)| l.volumen).sum();
    let capacidad: f64 = dentro.iter().map(|(p, _)| p.capacidad).sum();

    let cambios: Vec<_> = dentro
        .iter()
        .filter_map(|(p, l)| Some((p, cambio(p.serie, p.capacidad, *l, Plazo::Semana)?)))
        .collect();
    let semana = (!cambios.is_empty()).then(|| {
        let diferencia: f64 = cambios.iter().map(|(_, c)| c.volumen).sum();
        CambioTotal {
            volumen: diferencia,
            puntos: porcentaje(diferencia, cambios.iter().map(|(p, _)| p.capacidad).sum()),
            claves: cambios.iter().map(|(p, _)| p.clave).collect(),
        }
    });

    let largas: Vec<_> = dentro
        .iter()
        .filter(|(p, _)| {
            normal(p.serie, p.capacidad, nueva, 0.0).is_some_and(|n| n.anios >= ANIOS_PARA_TOTALES)
        })
        .collect();
    let comparacion = (!largas.is_empty()).then(|| {
        let nivel = porcentaje(
            largas.iter().map(|(_, l)| l.volumen).sum(),
            largas.iter().map(|(p, _)| p.capacidad).sum(),
        );
        let series: Vec<_> = largas.iter().map(|(p, _)| (p.serie, p.capacidad)).collect();
        Some(NormalTotal {
            normal: resumir(&historia(&series, nueva, nueva), nivel)?,
            porcentaje: nivel,
            claves: largas.iter().map(|(p, _)| p.clave).collect(),
        })
    });

    Some(Total {
        volumen,
        capacidad,
        porcentaje: porcentaje(volumen, capacidad),
        claves: dentro.iter().map(|(p, _)| p.clave).collect(),
        fuera,
        fecha_mas_vieja: dentro.iter().map(|(_, l)| l.fecha).min()?,
        fecha_mas_nueva: nueva,
        semana,
        normal: comparacion.flatten(),
    })
}
