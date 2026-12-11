"""Write bitstreams with one configuration bit flipped: the tests must catch every one of them.

    python3 -m of130.mutate   -> build/tests/mut_<name>.bits (+ .vec copied) and build/tests/mutants.txt
"""
import os
import shutil

from . import arch as A
from .make_tests import OUT

# (test, tile, field, bit of the field, what the flip breaks)
MUTANTS = [
    ("lut_00", (1, 2), "leaf0", 0, "function: leaf 0 becomes 1"),
    ("adder4", (2, 2), "imux0", 0, "routing: input x1 of s0 picks another source"),
    ("counter4", (4, 2), "clk", 0, "clock: q2 is clocked by global 1 instead of 0"),
    ("seqmodes", (4, 3), "clr_set", 0, "set becomes clear"),
    ("longshift", "iob", "oe_mode", 0, "I/O block: the output pad becomes an input"),
    ("iomodes", "iob", "inv_in", 0, "I/O block: input inversion of pad B2 lost"),
    ("clkdiv", "ccc", 1, 0, "CCC-GL: global 1 takes its pin instead of the divided clock"),
]


def main():
    lines = []
    for name, tile, fld, bit, what in MUTANTS:
        man = dict((l.split()[0], l.split()) for l in open(os.path.join(OUT, "manifest.txt")))
        _, size, np_, nb = man[name]
        w, h = map(int, size.split("x"))
        F = A.Fabric(w, h)
        bits = [l.strip() for l in open(os.path.join(OUT, name + ".bits")) if l.strip()]
        if tile == "iob":
            # the first pad whose I/O block is set in this bitstream and has the field set (or the output pad)
            vec = open(os.path.join(OUT, name + ".vec")).readline().split()
            oe = vec[3]
            if fld == "oe_mode":
                p = len(oe) - 1 - oe.rindex("1")
            else:
                p = F.pad_index[("B", 2)]
            pos = F.iob_base + p * A.IOB_BITS + A.IOB_LAYOUT[fld][0] + bit
        elif tile == "ccc":
            pos = F.ccc_base + fld * A.CCC_BITS + bit
        else:
            o, _ = A.TILE_LAYOUT[fld]
            pos = F.tile_index(*tile) * A.TILE_BITS + o + bit
        i = len(bits) - 1 - pos          # shift order is the chain reversed
        bits[i] = "1" if bits[i] == "0" else "0"
        m = "mut_" + name
        open(os.path.join(OUT, m + ".bits"), "w").write("\n".join(bits) + "\n")
        shutil.copy(os.path.join(OUT, name + ".vec"), os.path.join(OUT, m + ".vec"))
        shutil.copy(os.path.join(OUT, name + ".ioc"), os.path.join(OUT, m + ".ioc"))
        lines.append(f"{m} {size} {np_} {nb} {what}")
    open(os.path.join(OUT, "mutants.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
