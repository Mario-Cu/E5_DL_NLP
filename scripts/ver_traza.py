"""Vuelve a mostrar en la terminal una ejecución guardada. No necesita modelo ni dependencias.

Lee ``resultados/<tanda>/trazas/<config>_<caso>_<repetición>.json`` y no recalcula nada: todo lo que se ve
salió de esa ejecución. Las etiquetas están en inglés, como el README; el texto del modelo, tal cual.

Uso:  python scripts/ver_traza.py C07
      python scripts/ver_traza.py C06 --config smolagents
      python scripts/ver_traza.py --lista
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ANCHO = 92
SANGRIA = 11
COLORES = {"tenue": "2", "negrita": "1", "azul": "34", "verde": "32", "amarillo": "33", "rojo": "31"}


class Pantalla:
    def __init__(self, color: bool):
        self.color = color

    def pinta(self, texto: str, estilo: str | None) -> str:
        return f"\033[{COLORES[estilo]}m{texto}\033[0m" if self.color and estilo else texto

    def linea(self, etiqueta: str, texto: str, estilo: str | None = None) -> None:
        trozos = textwrap.wrap(texto, ANCHO - SANGRIA, break_on_hyphens=False) or [""]
        for i, trozo in enumerate(trozos):
            margen = (etiqueta if i == 0 else "").ljust(SANGRIA)
            print(self.pinta(margen, "tenue") + self.pinta(trozo, estilo))


def como_dict(contenido) -> dict | None:
    """El contenido puede venir ya como objeto, como JSON o como texto libre."""
    if isinstance(contenido, dict):
        return contenido
    try:
        valor = json.loads(contenido)
    except (TypeError, ValueError):
        return None
    return valor if isinstance(valor, dict) else None


def resumen_observacion(obs: dict) -> str:
    if obs.get("error"):
        return f"denied: {obs['error']['codigo']}" if obs["error"]["codigo"] == "corpus_no_autorizado" else f"error: {obs['error']['codigo']}"
    if "sistemas" in obs:
        con = [s["sistema"] for s in obs["sistemas"] if s["disponible"]]
        sin = [s["sistema"] for s in obs["sistemas"] if not s["disponible"]]
        return "results for " + (", ".join(con) or "none") + (f"; none for {', '.join(sin)}" if con and sin else "")
    if obs.get("fila"):
        f = obs["fila"]
        return f"{f['id']}  WER {f['wer']:.2f}  (S={f['s']} D={f['d']} I={f['i']} N={f['n']}, {f['particion']} split)"
    return f"{obs['sistema']}: {obs.get('disponibilidad') or obs['estado']}"  # en v1 el campo se llamaba `estado`


def resumen_respuesta(salida: dict) -> str:
    if salida.get("estado") == "comparacion":
        return "comparison, " + ("tie" if salida.get("resultado") == "empate" else f"{salida.get('ganador')} wins")
    return f"not enough data: {salida.get('motivo')}"


def mostrar(datos: dict, p: Pantalla) -> None:
    fila = datos["fila"]
    p.linea("question", datos["pregunta"], "negrita")

    textos = [t for t in datos["traza"] if t["tipo"] == "texto_modelo"]
    for t in datos["traza"]:
        if t["tipo"] == "llamada" and t["destino"] == "herramienta":
            args = t["argumentos"]
            orden = [args[k] for k in ("corpus", "idioma", "sistema") if k in args]
            p.linea("call", f"{t['nombre']}({', '.join(map(str, orden))})", "azul")
        elif t["tipo"] == "observacion":
            # smolagents junta en un texto las respuestas de varias herramientas, una por línea
            partes = [t["contenido"]] if isinstance(t["contenido"], dict) else str(t["contenido"]).splitlines()
            for obs in filter(None, map(como_dict, partes)):
                if "ok" in obs:
                    p.linea("tool", resumen_observacion(obs))
        elif t["tipo"] == "reintento":
            p.linea("sent back", str(t["contenido"]).splitlines()[0][:200], "amarillo")
        elif t["tipo"] == "texto_modelo":
            # si hubo otro texto después, el contrato o el verificador devolvieron este al modelo
            ultimo = t is textos[-1]
            if ultimo and fila["terminacion"] not in ("salida_invalida", "rechazada_verificador"):
                continue
            borrador = como_dict(t["contenido"])
            p.linea("rejected" if ultimo else "sent back", resumen_respuesta(borrador) if borrador else "free text instead of the agreed format", "amarillo")

    salida = datos["salida"]
    if salida is None:
        p.linea("no answer", f"{fila['terminacion']}  {fila['hallazgos_verificador'] or fila['error']}", "rojo")
    else:
        p.linea("answer", resumen_respuesta(salida), "verde" if fila["exito_tarea"] else "rojo")
        for extra in ("detalle", "pregunta_aclaracion"):
            if salida.get(extra):
                p.linea("", salida[extra])
    esperado = "as expected" if fila["exito_tarea"] else "NOT the expected outcome"
    p.linea("run", f"{fila['config']}, {fila['caso']}, {fila['tiempo_total_s']:.1f} s, "
                   f"{fila['solicitudes_modelo']} model requests, {esperado}", "tenue")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("caso", nargs="?", help="por ejemplo C01 (ver --lista)")
    ap.add_argument("--config", default="pydantic_mcp", choices=["smolagents", "pydantic_local", "pydantic_mcp"])
    ap.add_argument("--tanda", default="v3_verificada", help="carpeta de resultados/")
    ap.add_argument("--repeticion", type=int, default=1)
    ap.add_argument("--lista", action="store_true", help="muestra los casos y sus preguntas")
    ap.add_argument("--color", action="store_true", help="fuerza el color aunque la salida no sea una terminal")
    args = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    if args.lista or not args.caso:
        for c in json.loads((RAIZ / "evaluacion" / "casos.json").read_text(encoding="utf-8"))["casos"]:
            print(f"{c['id']:5s}{c['titulo']}")
        return
    ruta = RAIZ / "resultados" / args.tanda / "trazas" / f"{args.config}_{args.caso}_{args.repeticion}.json"
    if not ruta.is_file():
        raise SystemExit(f"No hay traza guardada en {ruta.relative_to(RAIZ)}")
    color = args.color or (sys.stdout.isatty() and "NO_COLOR" not in os.environ)
    mostrar(json.loads(ruta.read_text(encoding="utf-8")), Pantalla(color))


if __name__ == "__main__":
    main()
