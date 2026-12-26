"""python -m avisos [reporte]"""

import sys

from avisos import SinServidor, alertas, carpeta_datos, conectar, leer_env, reporte


def main(argumentos):
    if argumentos not in ([], ["reporte"]):
        print("Uso: python -m avisos [reporte]", file=sys.stderr)
        return 2
    leer_env()
    try:
        if not argumentos:
            return alertas.correr(conectar(), carpeta_datos())
        print(f"Reporte listo: {reporte.generar(conectar(), carpeta_datos())}")
        return 0
    except (SinServidor, reporte.NoCabe) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    for salida in (sys.stdout, sys.stderr):
        salida.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
