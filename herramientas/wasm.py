"""Compila `nucleo` a WebAssembly y lo copia a `web/nucleo.wasm`."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).parents[1]
DESTINO = "wasm32-unknown-unknown"
ORDEN = f"rustc -p nucleo --profile wasm --target {DESTINO} --crate-type cdylib".split()


def main():
    entorno = os.environ | {"CARGO_TARGET_DIR": str(RAIZ / "target")}
    cargo, rustc = "cargo", "rustc"
    # La copia local de Rust, si la hay, ya trae el destino.
    if locales := sorted(RAIZ.glob(".herramientas/rustup/toolchains/*/bin")):
        cargo, rustc = (shutil.which(p, path=str(locales[-1])) for p in (cargo, rustc))
        entorno["RUSTC"] = rustc
    try:
        libs = subprocess.run(
            [rustc, "--print", "target-libdir", "--target", DESTINO],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if not Path(libs).is_dir():
            sys.exit(f"Falta el destino de WebAssembly. Instálalo con: rustup target add {DESTINO}")
        subprocess.run([cargo, *ORDEN], cwd=RAIZ, env=entorno, check=True)
    except FileNotFoundError:
        sys.exit("No se encontró Rust. Instálalo desde https://rustup.rs")
    except subprocess.CalledProcessError as error:
        sys.exit(f"Falló la compilación.\n{error.stderr or ''}".strip())
    shutil.copyfile(RAIZ / "target" / DESTINO / "wasm" / "nucleo.wasm", RAIZ / "web" / "nucleo.wasm")
    print("Listo: web/nucleo.wasm")


if __name__ == "__main__":
    main()
