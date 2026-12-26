//! Proyección (D19 a D22) y simulador (D23). Lo calculado para una fecha usa solo lecturas hasta ella.
//!
//! Los niveles van en porcentaje de la capacidad.

use chrono::{Datelike, NaiveDate, TimeDelta, Weekday};
use serde::Serialize;

use crate::{Lectura, PRIMER_ANIO, TOLERANCIA, cercana, mismo_dia, percentil, porcentaje};

#[cfg(test)]
mod pruebas;

const PLAZOS_DIAS: [i64; 2] = [28, 84];
const MINIMO_ANIOS: usize = 10;
const MINIMO_ERRORES: usize = 52;
/// Puntos que mide al menos cada lado del rango al estirarlo.
const LADO_MINIMO: f64 = 0.5;
const PRIMER_ANIO_DE_PRUEBA: i32 = 2010;
/// Días de diferencia que se aceptan para "lo que pasó después".
const TOLERANCIA_PLAZO: i64 = 3;

/// Si lo que pasó cayó en el rango, bordes incluidos: un redondeo de la máquina no decide.
fn dentro(real: f64, abajo: f64, arriba: f64) -> bool {
    (abajo - 1e-9..=arriba + 1e-9).contains(&real)
}

fn hasta(serie: &[Lectura], fecha: NaiveDate) -> &[Lectura] {
    &serie[..serie.partition_point(|l| l.fecha <= fecha)]
}

/// El rango sin estirar.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Pronostico {
    pub abajo: f64,
    pub centro: f64,
    pub arriba: f64,
    pub anios: usize,
}

impl Pronostico {
    fn lados(&self) -> (f64, f64) {
        ((self.centro - self.abajo).max(LADO_MINIMO), (self.arriba - self.centro).max(LADO_MINIMO))
    }

    /// Cuántas veces habría que estirar el lado del rango para alcanzar lo que pasó.
    fn veces(&self, real: f64) -> f64 {
        let (abajo, arriba) = self.lados();
        (real - self.centro).abs() / if real >= self.centro { arriba } else { abajo }
    }

    fn estirado(&self, factor: f64, tope: f64) -> (f64, f64) {
        let (abajo, arriba) = self.lados();
        ((self.centro - factor * abajo).max(0.0), (self.centro + factor * arriba).min(tope))
    }
}

/// Aplica al nivel de `fecha` los cambios que hubo desde ese día en años anteriores (D19).
pub fn pronostico(
    serie: &[Lectura],
    capacidad: f64,
    capacidad_maxima: f64,
    fecha: NaiveDate,
    plazo_dias: i64,
) -> Option<Pronostico> {
    let serie = hasta(serie, fecha);
    let nivel = porcentaje(serie.last()?.volumen, capacidad);
    let tope = porcentaje(capacidad_maxima, capacidad);
    let mut valores: Vec<f64> = (PRIMER_ANIO..fecha.year())
        .filter_map(|anio| {
            let a = cercana(serie, mismo_dia(fecha, anio)?, TOLERANCIA)?;
            let b = cercana(serie, a.fecha + TimeDelta::days(plazo_dias), TOLERANCIA_PLAZO)?;
            Some((nivel + porcentaje(b.volumen - a.volumen, capacidad)).clamp(0.0, tope))
        })
        .collect();
    if valores.len() < MINIMO_ANIOS {
        return None;
    }
    valores.sort_by(f64::total_cmp);
    let p = |p| percentil(&valores, p);
    Some(Pronostico { abajo: p(10.0), centro: p(50.0), arriba: p(90.0), anios: valores.len() })
}

/// Un miércoles del pasado cuyo resultado ya se conoce.
struct Caso {
    fecha: NaiveDate,
    /// Desde cuándo se conoce el resultado: el vencimiento o, si la lectura que lo da es posterior, ella.
    conocido: NaiveDate,
    nivel: f64,
    real: f64,
    pronostico: Pronostico,
}

/// En orden de fecha, y por lo tanto también de `conocido`.
fn casos(serie: &[Lectura], capacidad: f64, maxima: f64, plazo_dias: i64) -> Vec<Caso> {
    let Some(ultima) = serie.last() else { return Vec::new() };
    serie
        .iter()
        .filter(|l| l.fecha.weekday() == Weekday::Wed)
        .filter_map(|l| {
            let vence = l.fecha + TimeDelta::days(plazo_dias);
            let real = cercana(serie, vence, TOLERANCIA_PLAZO).filter(|_| vence <= ultima.fecha)?;
            Some(Caso {
                fecha: l.fecha,
                conocido: vence.max(real.fecha),
                nivel: porcentaje(l.volumen, capacidad),
                real: porcentaje(real.volumen, capacidad),
                pronostico: pronostico(serie, capacidad, maxima, l.fecha, plazo_dias)?,
            })
        })
        .collect()
}

/// Percentil 80 de los errores cuyo resultado ya se conocía en `fecha`.
fn factor_de(casos: &[Caso], fecha: NaiveDate) -> Option<f64> {
    let conocidos = &casos[..casos.partition_point(|c| c.conocido <= fecha)];
    if conocidos.len() < MINIMO_ERRORES {
        return None;
    }
    let mut veces: Vec<f64> = conocidos.iter().map(|c| c.pronostico.veces(c.real)).collect();
    veces.sort_by(f64::total_cmp);
    Some(percentil(&veces, 80.0))
}

/// Cuánto se estira cada lado del rango en `fecha` (D20).
pub fn factor(
    serie: &[Lectura],
    capacidad: f64,
    capacidad_maxima: f64,
    fecha: NaiveDate,
    plazo_dias: i64,
) -> Option<f64> {
    factor_de(&casos(hasta(serie, fecha), capacidad, capacidad_maxima, plazo_dias), fecha)
}

/// Cómo le fue al método con el pasado. Errores en puntos; aciertos en porcentaje de las veces.
#[derive(Clone, Copy, Debug, Serialize)]
pub struct Prueba {
    pub desde: NaiveDate,
    pub hasta: NaiveDate,
    pub casos: usize,
    pub error_medio: f64,
    pub error_si_no_cambia: f64,
    pub acierto: f64,
    pub acierto_sin_estirar: f64,
}

fn probar(casos: &[Caso], tope: f64) -> Option<Prueba> {
    let evaluados: Vec<(&Caso, f64)> = casos
        .iter()
        .filter(|c| c.fecha.year() >= PRIMER_ANIO_DE_PRUEBA)
        .filter_map(|c| Some((c, factor_de(casos, c.fecha)?)))
        .collect();
    let total = evaluados.len() as f64;
    let media = |valor: fn(&Caso) -> f64| evaluados.iter().map(|(c, _)| valor(c)).sum::<f64>() / total;
    let parte = |dentro: fn(&Caso, f64, f64) -> bool| {
        100.0 * evaluados.iter().filter(|(c, factor)| dentro(c, *factor, tope)).count() as f64 / total
    };
    Some(Prueba {
        desde: evaluados.first()?.0.fecha,
        hasta: evaluados.last()?.0.fecha,
        casos: evaluados.len(),
        error_medio: media(|c| (c.real - c.pronostico.centro).abs()),
        error_si_no_cambia: media(|c| (c.real - c.nivel).abs()),
        acierto: parte(|c, factor, tope| {
            let (abajo, arriba) = c.pronostico.estirado(factor, tope);
            dentro(c.real, abajo, arriba)
        }),
        acierto_sin_estirar: parte(|c, _, _| dentro(c.real, c.pronostico.abajo, c.pronostico.arriba)),
    })
}

/// La prueba con el pasado de un plazo (D21).
pub fn prueba(serie: &[Lectura], capacidad: f64, capacidad_maxima: f64, plazo_dias: i64) -> Option<Prueba> {
    let casos = casos(serie, capacidad, capacidad_maxima, plazo_dias);
    probar(&casos, porcentaje(capacidad_maxima, capacidad))
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct Nivel {
    pub porcentaje: f64,
    pub volumen: f64,
}

impl Nivel {
    fn de(porcentaje: f64, capacidad: f64) -> Self {
        Self { porcentaje, volumen: porcentaje * capacidad / 100.0 }
    }
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Rango {
    pub abajo: Nivel,
    pub centro: Nivel,
    pub arriba: Nivel,
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct PruebaDeHoy {
    #[serde(flatten)]
    pub prueba: Prueba,
    /// El factor con el que se estira el rango de hoy.
    pub factor: f64,
}

#[derive(Clone, Copy, Debug, Serialize)]
pub struct Horizonte {
    pub semanas: i64,
    pub fecha: NaiveDate,
    pub rango: Option<Rango>,
    pub prueba: PruebaDeHoy,
}

#[derive(Debug, Serialize)]
pub struct Proyeccion {
    pub publicada: bool,
    pub motivo: Option<String>,
    /// Vacío si no hay historia suficiente.
    pub plazos: Vec<Horizonte>,
}

impl Proyeccion {
    /// Deja la prueba a la vista, pero sin rango.
    pub fn retirar(&mut self, motivo: String) {
        self.publicada = false;
        self.motivo = Some(motivo);
        self.plazos.iter_mut().for_each(|p| p.rango = None);
    }
}

/// Lo que le falta a un plazo para poder publicarse (D22).
fn fallas(horizonte: &Horizonte) -> Vec<String> {
    let Horizonte { semanas, prueba: PruebaDeHoy { prueba: p, .. }, .. } = horizonte;
    let mut fallas = Vec::new();
    if !(75.0..=85.0).contains(&p.acierto) {
        fallas.push(format!(
            "el rango a {semanas} semanas acertó {:.1}% de las veces y debe acertar entre 75 y 85%",
            p.acierto
        ));
    }
    if p.error_medio >= p.error_si_no_cambia {
        fallas.push(format!(
            "a {semanas} semanas se equivocó {:.1} puntos, no menos que suponer que nada cambia ({:.1})",
            p.error_medio, p.error_si_no_cambia
        ));
    }
    if *semanas == 12 && p.error_medio > 15.0 {
        fallas.push(format!(
            "a 12 semanas se equivocó {:.1} puntos en promedio y no debe pasar de 15",
            p.error_medio
        ));
    }
    fallas
}

/// El rango a 4 y 12 semanas desde la última lectura, con su prueba y si se publica.
pub fn proyectar(serie: &[Lectura], capacidad: f64, capacidad_maxima: f64) -> Proyeccion {
    let tope = porcentaje(capacidad_maxima, capacidad);
    let nivel = |porcentaje| Nivel::de(porcentaje, capacidad);
    let plazos: Option<Vec<Horizonte>> = PLAZOS_DIAS
        .iter()
        .map(|&dias| {
            let fecha = serie.last()?.fecha;
            let hoy = pronostico(serie, capacidad, capacidad_maxima, fecha, dias)?;
            let casos = casos(serie, capacidad, capacidad_maxima, dias);
            let factor = factor_de(&casos, fecha)?;
            let (abajo, arriba) = hoy.estirado(factor, tope);
            Some(Horizonte {
                semanas: dias / 7,
                fecha: fecha + TimeDelta::days(dias),
                rango: Some(Rango { abajo: nivel(abajo), centro: nivel(hoy.centro), arriba: nivel(arriba) }),
                prueba: PruebaDeHoy { prueba: probar(&casos, tope)?, factor },
            })
        })
        .collect();
    let mut proyeccion = Proyeccion { publicada: true, motivo: None, plazos: plazos.unwrap_or_default() };
    let fallas: Vec<String> = proyeccion.plazos.iter().flat_map(fallas).collect();
    if proyeccion.plazos.is_empty() {
        proyeccion
            .retirar("Todavía no hay suficientes años de historia para calcular una proyección.".into());
    } else if !fallas.is_empty() {
        proyeccion
            .retirar(format!("No se muestra porque, al probarla con el pasado, {}.", fallas.join("; ")));
    }
    proyeccion
}

/// Qué pasaría desde `nivel` si se repiten los cambios de `anio` a partir del día de `fecha` (D23).
/// Devuelve las semanas 0 a 52; donde a ese año le falta una lectura, `None`. La primera vez que la
/// cuenta se sale de 0 o del tope se entrega cortada y ahí termina (D32).
pub fn repetir(
    serie: &[Lectura],
    capacidad: f64,
    capacidad_maxima: f64,
    nivel: f64,
    fecha: NaiveDate,
    anio: i32,
) -> Vec<(u32, Option<Nivel>)> {
    let tope = porcentaje(capacidad_maxima, capacidad);
    let inicio = mismo_dia(fecha, anio);
    let en = |semana: u32| {
        let dia = inicio?.checked_add_signed(TimeDelta::weeks(semana.into()))?;
        cercana(serie, dia, TOLERANCIA_PLAZO).map(|l| l.volumen)
    };
    let base = en(0);
    let mut topo = false;
    (0..=52)
        .map(|semana| {
            let libre = base.zip(en(semana)).filter(|_| !topo);
            let libre = libre.map(|(base, v)| nivel + porcentaje(v - base, capacidad));
            topo |= libre.is_some_and(|x| !(0.0..=tope).contains(&x));
            (semana, libre.map(|x| Nivel::de(x.clamp(0.0, tope), capacidad)))
        })
        .collect()
}
