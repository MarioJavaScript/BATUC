use super::*;

fn f(anio: i32, mes: u32, dia: u32) -> NaiveDate {
    NaiveDate::from_ymd_opt(anio, mes, dia).unwrap()
}

fn l(anio: i32, mes: u32, dia: u32, volumen: f64) -> Lectura {
    Lectura { fecha: f(anio, mes, dia), volumen }
}

/// Un 1 de junio por año, de `desde` en adelante, con esos volúmenes.
fn junios(desde: i32, volumenes: &[f64]) -> Vec<Lectura> {
    (desde..).zip(volumenes).map(|(a, v)| l(a, 6, 1, *v)).collect()
}

fn cerca(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-9, "{a} != {b}");
}

#[test]
fn porcentaje_de_la_capacidad() {
    cerca(porcentaje(50.0, 200.0), 25.0);
}

#[test]
fn lectura_mas_cercana() {
    let s = [l(2020, 1, 1, 1.0), l(2020, 1, 5, 2.0), l(2020, 1, 20, 3.0)];
    let en = |dia, tolerancia| cercana(&s, f(2020, 1, dia), tolerancia).map(|x| x.volumen);
    assert_eq!(en(3, 7), Some(1.0), "empate: la anterior");
    assert_eq!(en(4, 7), Some(2.0));
    assert_eq!(en(5, 0), Some(2.0));
    assert_eq!(en(12, 7), Some(2.0));
    assert_eq!(en(13, 6), None);
    assert_eq!(en(27, 7), Some(3.0));
    assert_eq!(en(28, 7), None);
    assert_eq!(cercana(&[], f(2020, 1, 1), 7), None);
}

#[test]
fn mismo_dia_de_otro_anio() {
    assert_eq!(mismo_dia(f(2024, 2, 29), 2023), Some(f(2023, 2, 28)));
    assert_eq!(mismo_dia(f(2024, 2, 29), 2020), Some(f(2020, 2, 29)));
    assert_eq!(mismo_dia(f(2026, 12, 23), 1991), Some(f(1991, 12, 23)));
}

#[test]
fn una_lectura_por_anio() {
    // A 7 días después, a 8, ningún dato, a 7 antes, la de hoy y una posterior que no cuenta.
    let s = [
        l(2020, 3, 7, 1.0),
        l(2021, 3, 8, 2.0),
        l(2023, 2, 21, 3.0),
        l(2024, 2, 29, 4.0),
        l(2024, 3, 1, 5.0),
    ];
    let anios = por_anio(&s, f(2024, 2, 29));
    assert_eq!((anios.len(), anios[0]), (34, (1991, None)));
    let esperado = [(2020, Some(s[0])), (2021, None), (2022, None), (2023, Some(s[2])), (2024, Some(s[3]))];
    assert_eq!(anios[29..], esperado);
}

#[test]
fn percentil_lineal() {
    let v = [10.0, 20.0, 30.0, 40.0];
    cerca(percentil(&v, 0.0), 10.0);
    cerca(percentil(&v, 10.0), 13.0);
    cerca(percentil(&v, 50.0), 25.0);
    cerca(percentil(&v, 100.0), 40.0);
    cerca(percentil(&[7.0], 90.0), 7.0);
}

#[test]
fn normal_con_cinco_anios() {
    // 1990 queda fuera por viejo y 2001 por ser el año en curso.
    let mut s = junios(1990, &[1.0, 100.0, 20.0, 60.0, 40.0, 80.0]);
    s.push(l(2001, 5, 30, 0.0));
    let n = normal(&s, 200.0, f(2001, 6, 1), 15.0).unwrap();
    // En %: 10, 20, 30, 40, 50.
    assert_eq!((n.anios, n.desde, n.con_menos), (5, 1991, 1));
    let p = n.percentiles;
    for (valor, esperado) in [(p.p10, 14.0), (p.p25, 20.0), (p.mediana, 30.0), (p.p75, 40.0), (p.p90, 46.0)] {
        cerca(valor, esperado);
    }
    assert_eq!((n.clase, n.texto), (Clase::PorDebajo, "Por debajo de lo normal"));
    assert!(normal(&s[..5], 200.0, f(2001, 6, 1), 15.0).is_none(), "cuatro años no bastan");
}

#[test]
fn clases_en_sus_limites() {
    let p = Percentiles { p10: 10.0, p25: 25.0, mediana: 50.0, p75: 75.0, p90: 90.0 };
    let casos = [
        (9.9, Clase::MuyPorDebajo),
        (10.0, Clase::PorDebajo),
        (25.0, Clase::Dentro),
        (75.0, Clase::Dentro),
        (90.0, Clase::PorEncima),
        (90.1, Clase::MuyPorEncima),
    ];
    for (nivel, clase) in casos {
        assert_eq!(p.clase(nivel), clase, "{nivel}");
    }
}

#[test]
fn banda_de_65_semanas_con_los_anios_anteriores() {
    let mut s: Vec<Lectura> = Vec::new();
    for anio in 1991..1996 {
        // Cada semana del año vale lo mismo: 10, 20, 30, 40 o 50.
        let mut dia = f(anio, 1, 1);
        while dia.year() == anio {
            s.push(Lectura { fecha: dia, volumen: 10.0 * f64::from(anio - 1990) });
            dia += TimeDelta::weeks(1);
        }
    }
    s.push(l(1996, 1, 10, 999.0));
    let b = banda(&s, 100.0);
    assert_eq!((b.len(), b[0].fecha, b[64].fecha), (65, f(1995, 1, 11), f(1996, 4, 3)));
    cerca(b[0].percentiles.mediana, 30.0);
    cerca(b[64].percentiles.p90, 46.0);
    assert!(banda(&[], 100.0).is_empty());
}

#[test]
fn cambios_por_plazo() {
    let s = [l(2025, 3, 3, 10.0), l(2026, 1, 30, 20.0), l(2026, 2, 19, 30.0), l(2026, 2, 28, 55.0)];
    let actual = s[3];
    let de = |plazo| cambio(&s, 500.0, actual, plazo);
    let esperado = |fecha, volumen, puntos| Some(Cambio { fecha, volumen, puntos });
    assert_eq!(de(Plazo::Semana), esperado(f(2026, 2, 19), 25.0, 5.0));
    assert_eq!(de(Plazo::Mes), esperado(f(2026, 1, 30), 35.0, 7.0));
    assert_eq!(de(Plazo::Anio), esperado(f(2025, 3, 3), 45.0, 9.0));
    assert_eq!(cambio(&s[3..], 500.0, actual, Plazo::Semana), None);
}

#[test]
fn frescura_de_una_lectura() {
    let de = |dia| frescura(f(2026, 12, dia), f(2026, 12, 25));
    for (dia, dias, aviso) in
        [(22, 3, Aviso::AlDia), (21, 4, Aviso::Amarillo), (18, 7, Aviso::Amarillo), (17, 8, Aviso::Rojo)]
    {
        assert_eq!(de(dia), Frescura { dias, aviso });
    }
}

#[test]
fn total_de_un_grupo() {
    // A y B tienen 20 años; C solo la de hoy, D está atrasada y E no tiene lecturas.
    let mut a = junios(2000, &[50.0; 20]);
    a[0].volumen = 10.0;
    a.extend([l(2020, 5, 25, 60.0), l(2020, 6, 1, 70.0)]);
    let mut b = junios(2000, &[100.0; 20]);
    b.push(l(2020, 5, 30, 120.0));
    let c = [l(2020, 6, 1, 30.0)];
    let d = [l(2020, 5, 24, 40.0)];
    let presa = |clave, capacidad, serie| Presa { clave, capacidad, serie };
    let t = total(&[
        presa("A", 100.0, &a[..]),
        presa("B", 300.0, &b),
        presa("C", 100.0, &c),
        presa("D", 100.0, &d),
        presa("E", 100.0, &[]),
    ])
    .unwrap();
    assert_eq!((t.claves.as_slice(), t.fuera.as_slice()), (&["A", "B", "C"][..], &["D", "E"][..]));
    assert_eq!((t.volumen, t.capacidad, t.porcentaje), (220.0, 500.0, 44.0));
    assert_eq!((t.fecha_mas_vieja, t.fecha_mas_nueva), (f(2020, 5, 30), f(2020, 6, 1)));
    let semana = t.semana.unwrap();
    assert_eq!((semana.volumen, semana.puntos, semana.claves), (10.0, 10.0, vec!["A"]));
    let normal = t.normal.unwrap();
    assert_eq!((normal.claves, normal.porcentaje), (vec!["A", "B"], 47.5));
    assert_eq!((normal.normal.anios, normal.normal.con_menos), (20, 20));
    cerca(normal.normal.percentiles.mediana, 37.5);
    assert!(total(&[presa("E", 100.0, &[])]).is_none());
}

#[test]
fn un_anio_del_total_exige_a_todas() {
    let a = junios(1991, &[10.0; 7]);
    let b = junios(1992, &[10.0; 6]);
    let h = historia(&[(&a, 100.0), (&b, 100.0)], f(1998, 6, 1), f(1998, 6, 1));
    assert_eq!((h.len(), h[0]), (6, (1992, 10.0)));
}

#[test]
fn puente_del_navegador() {
    let dia = |fecha: NaiveDate| (fecha - f(1970, 1, 1)).num_days() as i32;
    let pares: Vec<f64> = junios(1991, &[20.0, 40.0, 60.0, 80.0, 100.0])
        .iter()
        .flat_map(|x| [f64::from(dia(x.fecha)), x.volumen])
        .collect();
    let mut salida = [0.0; 8];
    let ptr = wasm::reservar(pares.len());
    unsafe {
        std::ptr::copy_nonoverlapping(pares.as_ptr(), ptr, pares.len());
        assert_eq!(wasm::normal(ptr, 5, 200.0, dia(f(1996, 6, 1)), 25.0, salida.as_mut_ptr()), 1);
        assert_eq!(wasm::normal(ptr, 4, 200.0, dia(f(1996, 6, 1)), 25.0, salida.as_mut_ptr()), 0);
        wasm::liberar(ptr, pares.len());
    }
    assert_eq!(salida, [5.0, 1991.0, 14.0, 20.0, 30.0, 40.0, 46.0, 2.0]);
}

#[test]
fn cambio_mas_rapido_de_lo_acostumbrado() {
    // 20 miércoles seguidos: cada semana sube 1 punto, salvo la última, que sube 10.
    let mut s: Vec<Lectura> =
        (0..20).map(|i| Lectura { fecha: f(2020, 1, 1) + TimeDelta::weeks(i), volumen: i as f64 }).collect();
    s[19].volumen = 28.0;
    assert!(es_rapido(&s, 100.0, -10.0), "cuenta la magnitud");
    assert!(!es_rapido(&s, 100.0, 1.9), "menos de 2 puntos");
    let parejas: Vec<Lectura> = s.iter().map(|l| Lectura { volumen: 5.0 * l.volumen, ..*l }).collect();
    assert!(!es_rapido(&parejas, 100.0, 5.0), "lo de siempre");
    assert!(!es_rapido(&s[..1], 100.0, 50.0), "sin cambios que comparar");
}

#[test]
fn puente_para_repetir() {
    let dia = |fecha: NaiveDate| (fecha - f(1970, 1, 1)).num_days() as i32;
    let pares = [f64::from(dia(f(2000, 3, 1))), 30.0, f64::from(dia(f(2000, 3, 8))), 40.0];
    let mut salida = [0.0; 106];
    let hoy = dia(f(2026, 3, 1));
    let n = unsafe { wasm::repetir(pares.as_ptr(), 2, 200.0, 240.0, 5.0, hoy, 2000, salida.as_mut_ptr()) };
    let (volumenes, porcentajes) = salida.split_at(53);
    assert_eq!((n, &volumenes[..2], &porcentajes[..2]), (2, &[10.0, 20.0][..], &[5.0, 10.0][..]));
    assert!(volumenes[2..].iter().chain(&porcentajes[2..]).all(|v| v.is_nan()));
}
