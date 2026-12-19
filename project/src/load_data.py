import csv
from pathlib import Path


def load_data():
    project_dir = Path(__file__).resolve().parent.parent
    file_path = project_dir / "data" / "Chocolate Sales.csv"

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        return list(reader)