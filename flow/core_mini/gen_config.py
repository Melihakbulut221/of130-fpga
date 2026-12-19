"""flow/core_mini: an 8 x 6 OF130 core built with exactly the recipe of flow/core (same generator, same tile, same
constraints), small enough to run sign-off in about an hour and look at its reports before the 64 x 12 run."""
import os
import runpy

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("OF130_CORE_SIZE", "8x6")
os.environ["OF130_CORE_DIR"] = HERE
runpy.run_path(os.path.join(HERE, "..", "core", "gen_config.py"), run_name="__main__")
