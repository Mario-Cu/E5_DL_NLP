"""Dibuja docs/img/resultados-{claro,oscuro}.svg con los aciertos de cada tanda real. Sin dependencias externas.

Cuenta ``exito_tarea`` en ``resultados/<tanda>/medidas.csv`` sobre las 17 ejecuciones de contenido: 13 casos, con C01 y C06
repetidos tres veces (sin T01-T03, que solo existen para MCP). Los textos están en inglés porque la figura es del README.

Uso:  python evaluacion/grafica.py [carpeta_de_salida]
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parent.parent
TANDAS = [  # carpeta, título, qué cambia
    ("base", "v1", "First version"),
    ("v2_base", "v2", "Stricter answer format, tool arguments described"),
    ("v2_prompted", "v2 + JSON as text", "Model writes JSON instead of calling an output tool"),
    ("v2_verificada", "v2 + verifier in the loop", "Rejected answers go back to the model"),
    ("v3_verificada", "v3", "Every missing field reported at once"),
]
CONFIGS = [("smolagents", "smolagents"), ("pydantic_local", "Pydantic AI"), ("pydantic_mcp", "Pydantic AI + MCP")]
TEMAS = {
    "claro": {"tinta": "#191919", "gris": "#666666", "pista": "#e9edf2", "barra": "#84b9f3", "final": "#257de0"},
    "oscuro": {"tinta": "#efefef", "gris": "#a3a3a3", "pista": "#262b33", "barra": "#1b64be", "final": "#519ced"},
}
X0, PASO, ANCHO_BARRA, Y0, ALTO_FILA, GROSOR = 356, 168, 116, 66, 50, 16


def aciertos(tanda: str) -> dict[str, tuple[int, int]]:
    with (RAIZ / "resultados" / tanda / "medidas.csv").open(encoding="utf-8") as fh:
        filas = [f for f in csv.DictReader(fh) if f["tipo"] != "transporte"]
    out = {}
    for config, _ in CONFIGS:
        propias = [f for f in filas if f["config"] == config]
        if propias:
            assert all(f["modo"] == "real" for f in propias)
            out[config] = (sum(f["exito_tarea"] == "True" for f in propias), len(propias))
    return out


def dibujar(tema: dict[str, str]) -> str:
    ancho, alto = X0 + PASO * len(CONFIGS), Y0 + ALTO_FILA * len(TANDAS) + 4
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {ancho} {alto}" width="{ancho}" height="{alto}" '
         f'font-family="-apple-system, \'Segoe UI\', \'Noto Sans\', Helvetica, Arial, sans-serif" role="img">',
         "<title>Runs with the expected outcome out of 17, by version and framework</title>"]

    def texto(x, y, contenido, color, tam=13, peso=400):
        s.append(f'<text x="{x}" y="{y}" fill="{tema[color]}" font-size="{tam}" font-weight="{peso}">{escape(contenido)}</text>')

    texto(0, 18, "Runs with the expected outcome, out of 17", "tinta", 15, 600)
    for c, (_, nombre) in enumerate(CONFIGS):
        texto(X0 + c * PASO, 46, nombre, "tinta", 13, 600)
    for t, (tanda, titulo, cambio) in enumerate(TANDAS):
        y = Y0 + t * ALTO_FILA
        final = t == len(TANDAS) - 1
        texto(0, y + 14, titulo, "tinta", 13, 600)
        texto(0, y + 31, cambio, "gris", 12)
        datos = aciertos(tanda)
        for c, (config, _) in enumerate(CONFIGS):
            x = X0 + c * PASO
            if config not in datos:
                texto(x, y + 20, "not run", "gris", 12)
                continue
            ok, n = datos[config]
            w = ANCHO_BARRA * ok / n
            s.append(f'<rect x="{x}" y="{y + 7}" width="{ANCHO_BARRA}" height="{GROSOR}" fill="{tema["pista"]}"/>')
            s.append(f'<path d="M{x} {y + 7}h{w - 4:.1f}a4 4 0 0 1 4 4v{GROSOR - 8}a4 4 0 0 1 -4 4h-{w - 4:.1f}z" '
                     f'fill="{tema["final" if final else "barra"]}"/>')
            texto(x + ANCHO_BARRA + 8, y + 20, str(ok), "tinta", 14, 600 if final else 400)
    return "\n".join(s) + "\n</svg>\n"


if __name__ == "__main__":
    destino = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "docs" / "img"
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, tema in TEMAS.items():
        (destino / f"resultados-{nombre}.svg").write_text(dibujar(tema), encoding="utf-8", newline="\n")
