use super::*;

fn f(anio: i32, mes: u32, dia: u32) -> NaiveDate {
    NaiveDate::from_ymd_opt(anio, mes, dia).unwrap()
}

fn l(fecha: NaiveDate, volumen: f64) -> Lectura {
    Lectura { fecha, volumen }
}

fn cerca(a: f64, b: f64) {
    assert!((a - b).abs() < 1e-9, "{a} != {b}");
}

/// Del 1 al 29 de junio de cada año de 1991 a 2000 subió 0, 1, ... 9; hoy hay `actual`.
fn diez_junios(actual: f64) -> Vec<Lectura> {
    let mut serie: Vec<Lectura> = (0..10)
        .flat_map(|i| [l(f(1991 + i, 6, 1), 50.0), l(f(1991 + i, 6, 29), 50.0 + f64::from(i))])
        .collect();
    serie.push(l(f(2001, 6, 1), actual));
    serie
}

#[test]
fn pronostico_con_diez_anios() {
    let p = pronostico(&diez_junios(20.0), 100.0, 150.0, f(2001, 6, 1), 28).unwrap();
    assert_eq!(p.anios, 10);
    cerca(p.abajo, 20.9);
    cerca(p.centro, 24.5);
    cerca(p.arriba, 28.1);
    let lleno = pronostico(&diez_junios(20.0), 100.0, 22.0, f(2001, 6, 1), 28).unwrap();
    assert_eq!((lleno.centro, lleno.arriba), (22.0, 22.0), "se corta en la capacidad máxima");
    assert_eq!(pronostico(&diez_junios(20.0)[2..], 100.0, 150.0, f(2001, 6, 1), 28), None, "nueve años");
    assert_eq!(pronostico(&diez_junios(20.0), 100.0, 150.0, f(2001, 6, 1), 84), None, "sin lectura a 84");
}

/// Rango de 40 a 60 con centro 50.
fn caso(fecha: NaiveDate, nivel: f64, real: f64) -> Caso {
    let pronostico = Pronostico { abajo: 40.0, centro: 50.0, arriba: 60.0, anios: 10 };
    Caso { fecha, conocido: fecha + TimeDelta::days(28), nivel, real, pronostico }
}

/// 52 casos de 2008 a los que habría que estirar 0, 0.1, ... 5.1 veces.
fn pasados() -> Vec<Caso> {
    (0..52).map(|i| caso(f(2008, 1, 2) + TimeDelta::weeks(i), 50.0, 50.0 + i as f64)).collect()
}

#[test]
fn veces_y_rango_estirado() {
    let p = Pronostico { abajo: 49.9, centro: 50.0, arriba: 60.0, anios: 10 };
    cerca(p.veces(80.0), 3.0);
    cerca(p.veces(49.0), 2.0); // el lado de abajo mide al menos 0.5
    assert_eq!(p.estirado(2.0, 65.0), (49.0, 65.0));
    assert_eq!(p.estirado(200.0, 3000.0).0, 0.0);
}

#[test]
fn factor_con_lo_que_ya_se_sabia() {
    let casos = pasados();
    cerca(factor_de(&casos, casos[51].conocido).unwrap(), 4.08);
    assert_eq!(factor_de(&casos, casos[50].conocido), None, "solo 51 conocidos");
}

#[test]
fn prueba_con_casos_a_mano() {
    let mut casos = pasados();
    casos.push(caso(f(2010, 1, 6), 70.0, 80.0));
    casos.push(caso(f(2010, 1, 13), 70.0, 95.0));
    let p = probar(&casos, 200.0).unwrap();
    assert_eq!((p.desde, p.hasta, p.casos), (f(2010, 1, 6), f(2010, 1, 13), 2));
    cerca(p.error_medio, 37.5);
    cerca(p.error_si_no_cambia, 17.5);
    assert_eq!((p.acierto, p.acierto_sin_estirar), (50.0, 0.0));
    assert!(probar(&casos[..52], 200.0).is_none(), "nada desde 2010");
}

#[test]
fn los_bordes_del_rango_cuentan() {
    // 0.1 + 0.2 no es exactamente 0.3 en la máquina.
    assert!(dentro(0.3, 0.1 + 0.2, 1.0) && dentro(0.1 + 0.2, 0.0, 0.3));
    assert!(!dentro(0.29, 0.3, 1.0));
}

#[test]
fn regla_para_publicar() {
    let en = |semanas, acierto, error_medio, error_si_no_cambia| {
        let prueba = Prueba {
            desde: f(2010, 1, 6),
            hasta: f(2010, 1, 6),
            casos: 1,
            error_medio,
            error_si_no_cambia,
            acierto,
            acierto_sin_estirar: 0.0,
        };
        let prueba = PruebaDeHoy { prueba, factor: 1.0 };
        fallas(&Horizonte { semanas, fecha: f(2010, 2, 3), rango: None, prueba }).len()
    };
    assert_eq!(en(4, 75.0, 1.0, 2.0), 0);
    assert_eq!(en(12, 85.0, 15.0, 16.0), 0);
    assert_eq!(en(4, 74.9, 2.0, 2.0), 2);
    assert_eq!(en(4, 80.0, 16.0, 17.0), 0, "el tope es solo a 12 semanas");
    assert_eq!(en(12, 85.1, 16.0, 15.0), 3);
}

/// Casi diaria, con huecos de dos días y sin patrón.
fn inventada() -> Vec<Lectura> {
    (0..8000)
        .filter(|i| !matches!(i % 11, 3 | 4))
        .map(|i| l(f(1991, 1, 1) + TimeDelta::days(i), ((i * 37 % 1009) as f64) / 10.0))
        .collect()
}

#[test]
fn sin_trampa() {
    let serie = inventada();
    let cambiada = |fecha| -> Vec<Lectura> {
        serie.iter().map(|x| l(x.fecha, if x.fecha > fecha { 999.0 } else { x.volumen })).collect()
    };
    // Días seguidos: caen en miércoles, en víspera de un vencimiento y en huecos.
    for dias in 6000..6015 {
        let fecha = f(1991, 1, 1) + TimeDelta::days(dias);
        for plazo in PLAZOS_DIAS {
            let calcular = |s: &[Lectura]| {
                (pronostico(s, 100.0, 120.0, fecha, plazo), factor(s, 100.0, 120.0, fecha, plazo))
            };
            let esperado = calcular(&serie);
            assert!(esperado.0.is_some() && esperado.1.is_some(), "{fecha}");
            assert_eq!(calcular(hasta(&serie, fecha)), esperado, "cortada en {fecha}");
            assert_eq!(calcular(&cambiada(fecha)), esperado, "con otro futuro desde {fecha}");
        }
    }
}

/// `probar` arma los casos una vez con toda la serie. En cada fecha con lectura, que son las que usa,
/// el factor es el mismo que si la serie terminara ahí.
#[test]
fn los_casos_de_toda_la_serie_dan_lo_mismo_que_los_de_la_cortada() {
    let serie = inventada();
    for plazo in PLAZOS_DIAS {
        let todos = casos(&serie, 100.0, 120.0, plazo);
        for fecha in serie.iter().map(|x| x.fecha).skip(3400).take(400) {
            let cortada = factor(&serie, 100.0, 120.0, fecha, plazo);
            assert_eq!(factor_de(&todos, fecha), cortada, "{fecha} a {plazo} días");
        }
    }
}

/// También en los días sin lectura: con un vencimiento en un hueco, el resultado no se conoce hasta
/// que llega la lectura que lo da.
#[test]
fn los_casos_de_toda_la_serie_no_usan_el_futuro() {
    let serie = inventada();
    for plazo in PLAZOS_DIAS {
        let todos = casos(&serie, 100.0, 120.0, plazo);
        for dias in 4200..4500 {
            let fecha = f(1991, 1, 1) + TimeDelta::days(dias);
            let otra: Vec<Lectura> =
                serie.iter().map(|x| l(x.fecha, if x.fecha > fecha { 999.0 } else { x.volumen })).collect();
            let cambiados = casos(&otra, 100.0, 120.0, plazo);
            assert_eq!(factor_de(&todos, fecha), factor_de(&cambiados, fecha), "{fecha} a {plazo} días");
        }
    }
}

#[test]
fn proyectar_con_y_sin_historia() {
    let p = proyectar(&inventada(), 100.0, 120.0);
    assert_eq!(p.plazos.iter().map(|h| h.semanas).collect::<Vec<_>>(), [4, 12]);
    assert_eq!(p.publicada, p.motivo.is_none());
    assert_eq!(p.publicada, p.plazos.iter().all(|h| h.rango.is_some()));
    let corta = proyectar(&diez_junios(20.0), 100.0, 150.0);
    assert!(!corta.publicada && corta.plazos.is_empty() && corta.motivo.is_some());
    assert!(proyectar(&[], 100.0, 150.0).plazos.is_empty());
}

#[test]
fn repetir_un_anio() {
    let dia = |semana| f(2000, 3, 1) + TimeDelta::weeks(semana);
    let en = |porcentaje, volumen| Some(Nivel { porcentaje, volumen });
    let correr = |serie: &[Lectura], nivel, anio| repetir(serie, 200.0, 240.0, nivel, f(2026, 3, 1), anio);
    let valores = |r: Vec<(u32, Option<Nivel>)>| r.into_iter().map(|p| p.1).collect::<Vec<_>>();

    // Falta la semana 2, la 3 da 0 exacto, la 4 se sale por abajo y la 5 volvería a subir.
    let baja = [l(dia(0), 30.0), l(dia(1), 40.0), l(dia(3), 20.0), l(dia(4), 0.0), l(dia(5), 300.0)];
    let r = valores(correr(&baja, 5.0, 2000));
    assert_eq!(r.len(), 53);
    assert_eq!(r[..5], [en(5.0, 10.0), en(10.0, 20.0), None, en(0.0, 0.0), en(0.0, 0.0)]);
    assert!(r[5..].iter().all(Option::is_none));

    // La semana 1 llega justo al tope, la 2 se pasa y la 3 volvería a bajar.
    let sube = [l(dia(0), 30.0), l(dia(1), 260.0), l(dia(2), 300.0), l(dia(3), 30.0)];
    let r = valores(correr(&sube, 5.0, 2000));
    assert_eq!(r[..4], [en(5.0, 10.0), en(120.0, 240.0), en(120.0, 240.0), None]);

    assert_eq!(valores(correr(&baja, 0.0, 2000))[..2], [en(0.0, 0.0), en(5.0, 10.0)], "vacía puede subir");
    assert!(valores(correr(&baja, 5.0, 1999)).iter().all(Option::is_none));
}
