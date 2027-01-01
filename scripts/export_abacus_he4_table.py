"""Export the He-4 table for ``ControlledPropertyTable`` from a pinned ABACUS checkout.

ABACUS is the helium-4 authority; this repository only consumes it. The commit,
provider hash and CoolProp version below are the ones CODEX pins in
``governance/physics/HE4_PROPERTY_AUTHORITY_PIN.yaml``. Nothing is exported at or
below 4.5 K, where HEPAK governs.

    python scripts/export_abacus_he4_table.py --abacus ../ABACUS          # write
    python scripts/export_abacus_he4_table.py --abacus ../ABACUS --check  # verify
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

COMMIT = "4c2f6695b177975c8983aff74e00ea37905835e3"
PROVIDER = "models/helium_properties/provider.py"
PROVIDER_SHA256 = "d1c6229317a3d8da958cbd82785473b981494fbda8ff56ad94c2cc7706834460"
COOLPROP = "7.2.0"
OUT = Path(__file__).resolve().parents[1] / "data" / "abacus_he4"

ATM = 101325
STATES = sorted(
    {(300.0, n * ATM) for n in (1, 2, 5, 10, 15)}  # helium_flow isobar table
    | {(t, p) for t in (20.0, 30.0, 50.0, 80.0, 150.0, 300.0) for p in (50000, ATM, 500000, 1000000)}  # CODEX grid
    | {(6.0, 300000), (15.0, 1000000), (300.0, 2000000)}  # CODEX probes above 4.5 K
    | {(t, 100000) for t in (4.6, 5.0, 6.0, 8.0, 10.0)}  # 1 bar vapour line
)


def load_provider(abacus: Path):
    path = abacus / PROVIDER
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != PROVIDER_SHA256:
        raise SystemExit(f"ABACUS provider is not the pinned one: {digest}")
    spec = importlib.util.spec_from_file_location("abacus_he4_provider", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def render(abacus: Path) -> dict[str, str]:
    provider = load_provider(abacus)
    lines = ["pressure_pa,temperature_k,density_kg_m3,enthalpy_j_kg"]
    for temperature, pressure in STATES:
        state = provider.state_tp(temperature, pressure)
        if state.backend_version != COOLPROP:
            raise SystemExit(f"CoolProp {COOLPROP} required, found {state.backend_version}")
        lines.append(f"{pressure},{temperature:g},{state.density_kg_m3:.8g},{state.enthalpy_J_kg:.8g}")
    table = "\n".join(lines) + "\n"
    manifest = {
        "source_class": "COOLPROP_CONTROLLED_EXPORT",
        "source_id": f"GBOGEB/ABACUS@{COMMIT}:{PROVIDER}",
        "source_sha256": PROVIDER_SHA256,
        "coolprop_version": COOLPROP,
        "table_sha256": hashlib.sha256(table.encode()).hexdigest(),
        "freshness": "CURRENT",
        "production_credit_allowed": False,
        "validity": "T > 4.5 K only; HEPAK governs at and below 4.5 K",
    }
    return {"points.csv": table, "manifest.json": json.dumps(manifest, indent=2) + "\n"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--abacus", type=Path, required=True, help="ABACUS checkout at the pinned commit")
    parser.add_argument("--check", action="store_true", help="fail if the committed files differ")
    args = parser.parse_args()
    for name, text in render(args.abacus).items():
        path = OUT / name
        if args.check:
            if path.read_bytes() != text.encode():
                raise SystemExit(f"{path} differs from the pinned ABACUS export")
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())
    print(f"{'verified' if args.check else 'wrote'} {len(STATES)} states from ABACUS {COMMIT[:7]}")


if __name__ == "__main__":
    main()
