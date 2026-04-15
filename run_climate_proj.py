"""Wrapper to run climate_projection with full error capture."""
import sys, traceback, logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("climate_proj_run.log", encoding="utf-8"),
    ],
)
try:
    from forest_carbon.config import load_config
    from forest_carbon.pipeline_runner import run_pipeline
    config = load_config("config/scenarios.yaml")
    ctx = run_pipeline(config, stages=["climate_projection"], skip_preflight=True)
    print(f"SUCCESS: {ctx.run_dir}", flush=True)
except Exception:
    traceback.print_exc()
    sys.exit(1)
