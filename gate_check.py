#!/usr/bin/env python3
"""Calcula fiabilidad y margen, y comprueba cabeceras de imágenes Open Graph."""

import argparse
import math
import struct
import sys
from pathlib import Path
from typing import Optional, Sequence, Tuple

__version__ = "1.0.0"


def finite(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise argparse.ArgumentTypeError("se requiere un número finito")
    return number


def chain(args: argparse.Namespace) -> int:
    p = args.p
    if not 0 < p <= 1 or not 0 <= args.catch <= 1:
        raise ValueError("se requiere 0 < p <= 1 y 0 <= catch <= 1")
    if args.steps < 1 or args.retries < 0:
        raise ValueError("steps debe ser >= 1 y retries >= 0")

    raw_chain = p ** args.steps
    q_c = (1.0 - p) * args.catch
    attempts = args.retries + 1
    if attempts <= 1000:
        p_eff = sum(p * (q_c ** i) for i in range(attempts))
        expected_calls = sum(q_c ** i for i in range(attempts))
    else:
        # La misma suma geométrica sin recorrer millones de reintentos.
        stop = p + (1.0 - p) * (1.0 - args.catch)
        expected_calls = (1.0 - q_c ** attempts) / stop if q_c < 1 else float(attempts)
        p_eff = p * expected_calls
    rescued_chain = p_eff ** args.steps
    print(f"p = {p:.2%}")
    print(f"raw_chain = {raw_chain:.2%}")
    print(f"p_eff = {p_eff:.2%}")
    print(f"rescued_chain = {rescued_chain:.2%}")
    print(f"expected_calls = {expected_calls:.4f}x")
    return 0 if rescued_chain >= 0.80 else 1


def margin(args: argparse.Namespace) -> int:
    if args.price <= 0 or args.tasks < 1 or args.drafts < 1:
        raise ValueError("se requiere price > 0, tasks >= 1 y drafts >= 1")
    if args.draft_cost < 0 or args.fixed_cost < 0:
        raise ValueError("los costos deben ser >= 0")
    if not 0 <= args.target < 1:
        raise ValueError("se requiere 0 <= target < 1")

    rev_per_task = args.price / args.tasks
    cost_per_task = args.drafts * args.draft_cost + args.fixed_cost
    if not rev_per_task or not math.isfinite(cost_per_task):
        raise ValueError("importe fuera del intervalo representable")
    gross_margin = (rev_per_task - cost_per_task) / rev_per_task
    if args.draft_cost > 0:
        max_drafts = (rev_per_task * (1.0 - args.target) - args.fixed_cost) / args.draft_cost
        limit = f"{max_drafts:.4f}"
    else:
        limit = "sin límite" if gross_margin >= args.target else "inviable por el costo fijo"
    print(f"Ingreso por tarea (rev_per_task) = {rev_per_task:.4f}")
    print(f"Costo real por tarea (cost_per_task) = {cost_per_task:.4f}")
    print(f"Margen bruto (margin) = {gross_margin:.2%}")
    print(f"Tope de borradores (max_drafts) = {limit}")
    return 0 if gross_margin >= args.target else 1


def dimensions(data: bytes) -> Tuple[int, int]:
    if data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR") and len(data) >= 24:
        return struct.unpack_from(">II", data, 16)
    if not data.startswith(b"\xff\xd8"):
        raise ValueError("se esperaba una cabecera PNG con IHDR o JPEG con SOF")

    pos = 2
    while pos < len(data) and data[pos] == 0xFF:
        while pos < len(data) and data[pos] == 0xFF:
            pos += 1
        if pos == len(data):
            break
        marker = data[pos]
        pos += 1
        if marker in (0x00, 0xD9, 0xDA):  # Fin o inicio de los datos comprimidos.
            break
        if marker == 0x01 or 0xD0 <= marker <= 0xD8:
            continue
        if pos + 2 > len(data):
            break
        size = struct.unpack_from(">H", data, pos)[0]
        if size < 2 or pos + size > len(data):
            break
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            if size < 7:
                break
            height, width = struct.unpack_from(">HH", data, pos + 3)
            return width, height
        pos += size
    raise ValueError("JPEG sin cabecera SOF válida")


def og(args: argparse.Namespace) -> int:
    path = args.path
    with path.open("rb") as file:
        # Con 300 KiB ya se incumple el límite. No hace falta leer el resto.
        data = file.read(300 * 1024)
    header = data.lstrip()
    if header.startswith(b"\xef\xbb\xbf"):
        header = header[3:].lstrip()
    if path.suffix.lower() == ".svg" or header[:5].lower().startswith((b"<svg", b"<?xml")):
        print("SVG/XML no admitido")
        return 1
    kb = len(data) / 1024.0
    if kb >= 300.0:
        print("El archivo pesa 300 KB o más")
        return 1
    width, height = dimensions(data)
    print(f"{width}x{height} · {kb:.3f} KB")
    return 0 if (width, height) in ((1200, 630), (1200, 627)) else 1


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="gate-check", description=__doc__)
    parser.add_argument("-V", "--version", action="version", version="%(prog)s " + __version__)
    commands = parser.add_subparsers(required=True, dest="command")

    reliability = commands.add_parser("chain", help="fiabilidad con reintentos")
    reliability.add_argument("--p", type=finite, required=True)
    reliability.add_argument("--steps", type=int, default=10)
    reliability.add_argument("--catch", type=finite, default=0.90)
    reliability.add_argument("--retries", type=int, default=2)
    reliability.set_defaults(run=chain)

    costs = commands.add_parser("margin", help="margen por tarea")
    costs.add_argument("--price", type=finite, required=True)
    costs.add_argument("--tasks", type=int, required=True)
    costs.add_argument("--drafts", type=finite, required=True)
    costs.add_argument("--draft-cost", type=finite, required=True)
    costs.add_argument("--fixed-cost", type=finite, default=0.04)
    costs.add_argument("--target", type=finite, default=0.50)
    costs.set_defaults(run=margin)

    image = commands.add_parser("og", help="formato, peso y dimensiones de una imagen")
    image.add_argument("path", type=Path)
    image.set_defaults(run=og)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError, OverflowError) as error:
        print(f"gate-check: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
