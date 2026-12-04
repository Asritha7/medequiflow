"""CP 8.2 entry point. Freeze inputs only."""
import argparse
from pathlib import Path

from medequiflow.evaluation_fixtures import freeze


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze"])
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    print("freeze.json SHA-256", freeze(args.out, args.protocol))


if __name__ == "__main__":
    main()
