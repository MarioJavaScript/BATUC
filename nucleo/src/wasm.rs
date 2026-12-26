//! Puente para el navegador (D16): números sueltos y arreglos de `f64`, sin más cálculo.

use chrono::NaiveDate;

use crate::{Lectura, proyeccion};

/// Número de día de chrono para el 1 de enero de 1970.
const EPOCA: i32 = 719_163;

fn fecha(dia: i32) -> Option<NaiveDate> {
    NaiveDate::from_num_days_from_ce_opt(dia.checked_add(EPOCA)?)
}

#[unsafe(no_mangle)]
pub extern "C" fn reservar(n: usize) -> *mut f64 {
    Box::into_raw(vec![0.0; n].into_boxed_slice()).cast()
}

/// # Safety
/// `ptr` y `n` deben ser los de una llamada a `reservar`, y se libera una sola vez.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn liberar(ptr: *mut f64, n: usize) {
    drop(unsafe { Box::from_raw(std::ptr::slice_from_raw_parts_mut(ptr, n)) });
}

/// # Safety
/// `ptr` apunta a `n` pares (día desde 1970-01-01, volumen).
unsafe fn serie(ptr: *const f64, n: usize) -> Option<Vec<Lectura>> {
    let pares = unsafe { std::slice::from_raw_parts(ptr, 2 * n) };
    pares
        .as_chunks::<2>()
        .0
        .iter()
        .map(|par| Some(Lectura { fecha: fecha(par[0] as i32)?, volumen: par[1] }))
        .collect()
}

/// Escribe en `salida`: años, desde, p10, p25, mediana, p75, p90 y con_menos.
///
/// # Safety
/// `ptr` apunta a `n` pares (día desde 1970-01-01, volumen) y `salida` a ocho `f64`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn normal(
    ptr: *const f64,
    n: usize,
    capacidad: f64,
    dia: i32,
    nivel: f64,
    salida: *mut f64,
) -> i32 {
    let serie = unsafe { serie(ptr, n) };
    let Some(r) = serie.zip(fecha(dia)).and_then(|(s, f)| crate::normal(&s, capacidad, f, nivel)) else {
        return 0;
    };
    let p = r.percentiles;
    let numeros = [r.anios as f64, r.desde.into(), p.p10, p.p25, p.mediana, p.p75, p.p90, r.con_menos as f64];
    unsafe { std::ptr::copy_nonoverlapping(numeros.as_ptr(), salida, numeros.len()) };
    1
}

/// Escribe en `salida` los volúmenes de las semanas 0 a 52 y luego sus porcentajes (NaN donde falta).
/// Devuelve cuántas semanas tienen dato.
///
/// # Safety
/// `ptr` apunta a `n` pares (día desde 1970-01-01, volumen) y `salida` a 106 `f64`.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn repetir(
    ptr: *const f64,
    n: usize,
    capacidad: f64,
    maxima: f64,
    nivel: f64,
    dia: i32,
    anio: i32,
    salida: *mut f64,
) -> i32 {
    let salida = unsafe { std::slice::from_raw_parts_mut(salida, 106) };
    salida.fill(f64::NAN);
    let Some((serie, fecha)) = unsafe { serie(ptr, n) }.zip(fecha(dia)) else {
        return 0;
    };
    let (volumenes, porcentajes) = salida.split_at_mut(53);
    for (semana, valor) in proyeccion::repetir(&serie, capacidad, maxima, nivel, fecha, anio) {
        if let Some(valor) = valor {
            volumenes[semana as usize] = valor.volumen;
            porcentajes[semana as usize] = valor.porcentaje;
        }
    }
    porcentajes.iter().filter(|v| !v.is_nan()).count() as i32
}
