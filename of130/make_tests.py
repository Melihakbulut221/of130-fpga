"""Place, route and write bitstream + vectors for every hand-placed test design.

    python3 -m of130.make_tests      -> build/tests/<name>.bits, .vec, .ioc and build/tests/manifest.txt
"""
import json
import os

from . import designs, golden, pnr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "tests")


def write_test(name, F, cells, io, d, steps, bits, out_dir=OUT):
    with open(os.path.join(out_dir, name + ".bits"), "w") as f:
        f.write("\n".join(str(b) for b in bits) + "\n")
    with open(os.path.join(out_dir, name + ".vec"), "w") as f:
        f.write("\n".join(golden.vectors(F, cells, io, d, steps)) + "\n")
    with open(os.path.join(out_dir, name + ".ioc"), "w") as f:
        f.write(golden.static_controls(F, io) + "\n")
    return f"{name} {F.w}x{F.h} {F.npads} {F.chain_bits}"


def main():
    os.makedirs(OUT, exist_ok=True)
    man, report = [], {}
    for name, (d, steps) in designs.all_tests():
        F, cells, io, bits, stats = pnr.build(d)
        man.append(write_test(name, F, cells, io, d, steps, bits))
        report[name] = stats
        print(f"{name:10s} {F.w}x{F.h}  cells {stats['cells']:3d}  nets {stats['nets']:3d}  segments {stats['segments']:4d}  "
              f"tries {stats['attempts']}  chain {stats['chain_bits']}")
    with open(os.path.join(OUT, "manifest.txt"), "w") as f:
        f.write("\n".join(man) + "\n")
    with open(os.path.join(OUT, "pnr_report.json"), "w") as f:
        json.dump(report, f, indent=1)


if __name__ == "__main__":
    main()
