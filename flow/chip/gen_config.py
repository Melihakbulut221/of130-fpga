"""flow/chip: the padded 64 x 12 OF130 chip (of130/gen_chip.py): the core of flow/core with the same recipe, inside a
ring of SkyWater sky130_ef_io pads. Written by flow/core/gen_config.py with OF130_CHIP set (see flow/chip/chip_cfg.py)."""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["OF130_CHIP"] = "1"
os.environ["OF130_CORE_DIR"] = HERE
runpy.run_path(os.path.join(HERE, "..", "core", "gen_config.py"), run_name="__main__")
