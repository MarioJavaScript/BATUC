use std::{env, error::Error, path::PathBuf};

use servidor::api::{Config, app};

fn variable(nombre: &str, omision: &str) -> String {
    env::var(nombre).ok().filter(|v| !v.is_empty()).unwrap_or_else(|| omision.into())
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn Error>> {
    let hoy = variable("BATUC_HOY", "");
    let config = Config {
        datos: PathBuf::from(variable("BATUC_DATOS", "datos")),
        web: PathBuf::from(variable("BATUC_WEB", "web")),
        hoy: (!hoy.is_empty()).then(|| hoy.parse()).transpose()?,
    };
    let host = variable("BATUC_HOST", "127.0.0.1");
    let puerto: u16 = variable("BATUC_PUERTO", "8080").parse()?;
    let escucha = tokio::net::TcpListener::bind((host.as_str(), puerto)).await?;
    println!("BATUC en http://{}", escucha.local_addr()?);
    axum::serve(escucha, app(config)).await?;
    Ok(())
}
