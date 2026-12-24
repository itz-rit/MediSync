from app.db import engine, demo
from app.views import queries
from openpyxl import Workbook
from pathlib import Path
import csv

if not demo:
    raise RuntimeError("Export synthetic data only")
dest = Path(__file__).resolve().parents[1] / "powerbi" / "datasets"
dest.mkdir(exist_ok=True, parents=True)
book = Workbook(write_only=True)
with engine.connect() as c:
    for key in queries(c.dialect.name):
        name = "vw_" + key
        rows = c.exec_driver_sql("SELECT * FROM " + name)
        columns = list(rows.keys())
        assert not set(columns) & {"patient", "name", "email", "phone", "dob", "notes"}
        sheet = book.create_sheet(name)
        with (dest / (name + ".csv")).open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            sheet.append(columns)
            for row in rows:
                writer.writerow(row)
                sheet.append(list(row))
book.save(dest / "MediSync.xlsx")
