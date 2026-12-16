import argparse, json
from .database import Base, engine, SessionLocal
from .ingestion import sync_inputs

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Synchronize simulation CSV inputs into SQLite")
    parser.add_argument("--input-dir", default=None, help="Input root containing revision folders")
    parser.add_argument("--no-seed-demands", action="store_true", help="Do not create initial rev1 finding demands")
    args = parser.parse_args()
    from pathlib import Path
    from .config import INPUT_DIR
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        report = sync_inputs(db, Path(args.input_dir).resolve() if args.input_dir else INPUT_DIR, seed_demands=not args.no_seed_demands)
    print(json.dumps(report, indent=2))
