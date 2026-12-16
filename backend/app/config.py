import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'simulation.db'}")
INPUT_DIR = Path(os.getenv("SIMULATION_INPUT_DIR", BASE_DIR / "Inputs")).resolve()
LIMIT_MM = 15.0
ASSESSMENT_MAX_HZ = 50.0
PROJECT_NAME = os.getenv("PROJECT_NAME", "Engineering Simulation")
