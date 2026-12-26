from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from datetime import date
import csv, base64, io
from . import db
from .db import T, s, now, insert
from .analytics import summary
from .predictions import forecast
from .controls import admin, check
from .automation import emit, D

router = APIRouter(prefix="/api/v1/reports")
kinds = {
    "Daily operations": "Visits",
    "Weekly appointments": "Visits",
    "Monthly performance": "Monthly",
    "Department performance": "Departments",
    "Doctor utilisation": "Doctors",
    "Bed occupancy": "Occupancy",
    "Medicine inventory": "Inventory",
    "Medicine expiry": "Inventory",
    "Revenue": "Revenue",
    "Outstanding payments": "Outstanding",
    "Predictive analytics": "Predictions",
}
types = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
}


class Spec(BaseModel):
    name: str
    start: date
    end: date
    department: str = ""
    format: str = "pdf"
    preview: bool = False


def render(lines, fmt):
    buf = io.BytesIO()
    if fmt == "csv":
        stream = io.StringIO()
        csv.writer(stream).writerows(lines)
        return stream.getvalue().encode("utf-8-sig")
    if fmt == "xlsx":
        from openpyxl import Workbook

        book = Workbook()
        for r in lines:
            book.active.append(r)
        book.active.oddFooter.center.text = "Page &P of &N"
        book.active.freeze_panes = "A5"
        book.save(buf)
    else:
        from reportlab.pdfgen.canvas import Canvas
        from reportlab.lib.pagesizes import landscape, A4
        import textwrap

        pdf = Canvas(buf, pagesize=landscape(A4))
        y = 0
        for row in lines:
            for line in textwrap.wrap(
                "  |  ".join("—" if x is None else str(x) for x in row), 140
            ):
                if y < 40:
                    if y:
                        pdf.showPage()
                    pdf.setFillColorRGB(0.03, 0.27, 0.35)
                    pdf.setFont("Helvetica-Bold", 14)
                    pdf.drawString(28, 558, lines[0][0][:90])
                    pdf.setFont("Helvetica", 9)
                    pdf.drawString(740, 20, "Page " + str(pdf.getPageNumber()))
                    y = 534
                pdf.drawString(28, y, line)
                y -= 14
        pdf.save()
    return buf.getvalue()


def generate(c, h, spec):
    check(spec.name in kinds and spec.format in types, "Invalid report settings")
    out = summary(c, h, spec.start, spec.end, spec.department)
    key = kinds[spec.name]
    if key == "Predictions":
        rows = forecast(c, h, True)
    elif key == "Outstanding":
        i = T["invoices"].c
        rows = [
            dict(r)
            for r in c.execute(
                s.select(
                    i.id, i.service, ((i.amount - i.paid) / 100.0).label("balance_INR")
                ).where(
                    i.hospital == h,
                    i.amount > i.paid,
                    i.created >= str(spec.start),
                    i.created < str(spec.end) + "T99",
                    i.department == spec.department if spec.department else s.true(),
                )
            ).mappings()
        ]
    else:
        rows = out["tables"][key]
    if spec.name == "Medicine expiry":
        rows = sorted(rows, key=lambda r: r["expiry"])
    if spec.preview:
        return dict(rows=rows, kpis=out["kpis"])
    hospital = c.scalar(s.select(T["hospitals"].c.name).where(T["hospitals"].c.id == h))
    lines = [
        [hospital + " / " + spec.name],
        [str(spec.start), str(spec.end), now(), spec.department or "Hospital"],
        *[[k, v] for k, v in out["kpis"].items()],
    ]
    if rows:
        lines += [list(rows[0])] + [list(r.values()) for r in rows]
    lines = [
        [
            (
                "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                else v
            )
            for v in row
        ]
        for row in lines
    ]
    content = render(lines, spec.format)
    id = insert(c, h, "reports", name=spec.name, parameters=spec.model_dump_json())
    insert(
        c,
        h,
        "report_files",
        report=id,
        format=spec.format,
        content=base64.b64encode(content).decode(),
    )
    return {"id": id}


def daily(c, h, day):
    # Serialize the check and report creation even if two worker ticks overlap.
    if c.dialect.name == "postgresql":
        hospitals = T["hospitals"].c
        c.execute(s.select(hospitals.id).where(hospitals.id == h).with_for_update())
    if c.scalar(
        D.select().where(D.c.hospital == h, D.c.dedup == "report.daily:" + day)
    ):
        return
    result = generate(c, h, Spec(name="Daily operations", start=day, end=day))
    emit(c, h, "report.daily", result["id"], day)


@router.get("")
def history(u=Depends(admin)):
    r, f = T["reports"], T["report_files"]
    with db.engine.connect() as c:
        return {
            "kinds": list(kinds),
            "history": c.execute(
                s.select(r.c.id, r.c.name, r.c.created, f.c.format)
                .join(f)
                .where(r.c.hospital == u.hospital)
                .order_by(r.c.created.desc())
            )
            .mappings()
            .all(),
        }


@router.post("/generate")
def create(spec: Spec, u=Depends(admin)):
    with db.engine.begin() as c:
        return generate(c, u.hospital, spec)


@router.get("/{id}/download")
def download(id: str, u=Depends(admin)):
    t = T["report_files"]
    with db.engine.connect() as c:
        row = (
            c.execute(t.select().where(t.c.hospital == u.hospital, t.c.report == id))
            .mappings()
            .first()
        )
        check(row, "Missing report", 404)
        return Response(
            base64.b64decode(row.content),
            media_type=types[row.format],
            headers={
                "Content-Disposition": f'attachment; filename="MediSync-{id}.{row.format}"'
            },
        )
