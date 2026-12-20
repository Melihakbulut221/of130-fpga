"""flow/chip_mini: the padded 8 x 6 OF130 chip, the recipe of flow/chip on the small array (about half an hour)."""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("OF130_CORE_SIZE", "8x6")
os.environ["OF130_CHIP"] = "1"
os.environ["OF130_CORE_DIR"] = HERE
runpy.run_path(os.path.join(HERE, "..", "core", "gen_config.py"), run_name="__main__")
