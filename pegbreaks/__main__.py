import argparse

from . import data, report


def main():
    ap = argparse.ArgumentParser(prog="python -m pegbreaks", description="Peg breaks and fatigue: full study.")
    ap.add_argument("command", choices=["download", "run"], help="download the data, or run the whole study")
    ap.add_argument("--quick", action="store_true", help="skip the sensitivity runs and the power simulation")
    a = ap.parse_args()
    if a.command == "download":
        data.load_all()
    else:
        report.run(quick=a.quick)


if __name__ == "__main__":
    main()
