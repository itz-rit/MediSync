import json
from .automation import emit
from .storage import storage
from .controls import pdf, expire, hours
from datetime import date
from fastapi import Depends
from . import db
from .db import T, s, insert, now, roles
from .access import check, get, query, auth, slots


def options(c, h, target):
    t = T["settings"].c
    return json.loads(
        c.scalar(s.select(t.data).where(t.hospital == h, t.target == target)) or "{}"
    )


def install(app, transaction, audit, status):
    @app.get("/api/v1/workspace")
    def workspace(u=Depends(auth)):
        i = roles.index(u.role)
        keys = set()

        def include(indices, names):
            if str(i) in indices:
                keys.update(names.split())

        include("0123456", "notifications")
        include("012346", "patients doctors departments appointments queue_tokens")
        include("01", "staff")
        include("0123", "doctor_leaves")
        include("01346", "consultations prescriptions vital_signs")
        include("01246", "admissions")
        include("0124", "beds wards")
        include("0135", "medicines")
        include("015", "suppliers stock_transactions prescriptions purchase_orders")
        include("0126", "invoices payments")
        if "beds" in keys:
            with transaction() as c:
                expire(c, u.hospital)
        with db.engine.connect() as c:
            data = {}
            for k in keys:
                if k == "purchase_orders":
                    stmt = T[k].select().where(T[k].c.hospital == u.hospital)
                elif k == "payments" and i == 6:
                    t = T[k]
                    stmt = t.select().where(
                        t.c.hospital == u.hospital,
                        t.c.invoice.in_(
                            query("invoices", u).with_only_columns(T["invoices"].c.id)
                        ),
                    )
                else:
                    stmt = query(k, u)
                data[k] = [dict(r) for r in c.execute(stmt).mappings()]
            if i in (4, 6):
                a, q = T["appointments"], T["queue_tokens"]
                active = c.execute(
                    s.select(a.c.doctor, q.c.number, q.c.status)
                    .select_from(q.join(a))
                    .where(
                        a.c.hospital == u.hospital,
                        a.c.slot.startswith(now()[:10]),
                        q.c.status.in_(["Waiting", "Called", "Consulting"]),
                    )
                ).all()
                for token in data["queue_tokens"]:
                    if token["status"] != "Waiting":
                        continue
                    doctor = next(
                        (r.doctor for r in active if r.number == token["number"]), None
                    )
                    line = [r for r in active if r.doctor == doctor]
                    token["position"] = sum(
                        r.status == "Waiting" and r.number <= token["number"]
                        for r in line
                    )
                    token["minutes"] = 15 * (
                        token["position"] - 1 + sum(r.status != "Waiting" for r in line)
                    )
            if "purchase_orders" in data:
                t = T["purchase_order_items"]
                items = {
                    r.purchase: r
                    for r in c.execute(
                        t.select().where(t.c.hospital == u.hospital)
                    ).mappings()
                }
                for purchase in data["purchase_orders"]:
                    item = items.get(purchase["id"])
                    if item:
                        purchase.update(medicine=item.medicine, quantity=item.quantity)
            if i in [0, 1, 2]:
                holds = {
                    r.bed: r
                    for r in c.execute(
                        T["reservations"]
                        .select()
                        .where(T["reservations"].c.hospital == u.hospital)
                    ).mappings()
                }
                for bed in data["beds"]:
                    if bed["id"] in holds:
                        hold = holds[bed["id"]]
                        bed.update(patient=hold.patient, expires=hold.expires)
            prefs = {
                r.target: json.loads(r.data)
                for r in c.execute(
                    T["settings"].select().where(T["settings"].c.hospital == u.hospital)
                ).mappings()
            }
            for k in ["departments", "doctors"]:
                for r in data.get(k, []):
                    r.update(prefs.get(r["id"], {}))
            if i in [0, 1, 3, 4, 6]:
                t = T["patient_documents"].c
                data["documents"] = [
                    dict(r)
                    for r in c.execute(
                        s.select(t.id, t.name, t.patient, t.created).where(
                            t.hospital == u.hospital,
                            t.patient.in_(
                                query("patients", u).with_only_columns(
                                    T["patients"].c.id
                                )
                            ),
                        )
                    ).mappings()
                ]
            if i in [0, 1, 2, 3]:
                t = T["appointment_status_history"]
                data["history"] = [
                    dict(r)
                    for r in c.execute(
                        t.select().where(
                            t.c.hospital == u.hospital,
                            t.c.appointment.in_(
                                query("appointments", u).with_only_columns(
                                    T["appointments"].c.id
                                )
                            ),
                        )
                    ).mappings()
                ]
            if i in [0, 1, 2, 6]:
                t = T["invoice_items"]
                data["items"] = [
                    dict(r)
                    for r in c.execute(
                        t.select().where(
                            t.c.hospital == u.hospital,
                            t.c.invoice.in_(
                                query("invoices", u).with_only_columns(
                                    T["invoices"].c.id
                                )
                            ),
                        )
                    ).mappings()
                ]
            if i in [0, 1, 2, 4]:
                t = T["bed_allocations"]
                data["transfers"] = [
                    dict(r)
                    for r in c.execute(
                        t.select().where(
                            t.c.hospital == u.hospital,
                            t.c.admission.in_(
                                query("admissions", u).with_only_columns(
                                    T["admissions"].c.id
                                )
                            ),
                        )
                    ).mappings()
                ]
            if i in [3, 4, 6]:
                m = T["medicines"]
                data["products"] = [
                    dict(r)
                    for r in c.execute(
                        s.select(m.c.id, m.c.name).where(
                            m.c.hospital == u.hospital,
                            m.c.id.in_([r["medicine"] for r in data["prescriptions"]]),
                        )
                    ).mappings()
                ]
            return dict(role=u.role, doctor=u.doctor, today=now()[:10], data=data)

    @app.get("/api/v1/display")
    def display():
        check(db.demo, "Local display only", 403)
        a, q, d = T["appointments"], T["queue_tokens"], T["doctors"]
        with db.engine.connect() as c:
            return (
                c.execute(
                    s.select(q.c.number, q.c.status, d.c.name)
                    .select_from(q.join(a).join(d, a.c.doctor == d.c.id))
                    .where(
                        a.c.slot.startswith(now()[:10]),
                        q.c.status.in_(["Waiting", "Called", "Consulting"]),
                    )
                    .order_by(q.c.number)
                )
                .mappings()
                .all()
            )

    @app.get("/api/v1/documents/{id}")
    def document(id: str, u=Depends(auth)):
        check(roles.index(u.role) in [0, 1, 3, 4, 6], "Access denied", 403)
        with db.engine.connect() as c:
            t = T["patient_documents"]
            row = (
                c.execute(t.select().where(t.c.hospital == u.hospital, t.c.id == id))
                .mappings()
                .first()
            )
            check(row, "Missing document", 404)
            get(c, "patients", row.patient, u)
            return row.content if db.demo else storage(row.content)

    @app.post("/api/v1/actions/{action}")
    def perform(action: str, x: dict[str, str], u=Depends(auth)):
        i = roles.index(u.role)
        h = u.hospital
        today = now()[:10]
        with transaction() as c:
            check(
                all(
                    len(v) <= 5000 or (k == "content" and action == "document")
                    for k, v in x.items()
                ),
                "Field too long",
            )

            def permit(indices):
                check(str(i) in indices, "Access denied", 403)

            def val(k):
                v = x.get(k, "").strip()
                check(v, "Required field " + k)
                return v

            def num(k, minimum=0, maximum=100000000):
                v = val(k)
                check(
                    v.isascii()
                    and v.isdigit()
                    and len(v) <= 10
                    and minimum <= int(v) <= maximum,
                    "Invalid " + k,
                )
                return int(v)

            def day(k):
                try:
                    return date.fromisoformat(val(k)).isoformat()
                except ValueError:
                    check(False, "Invalid date")

            def add(k, **kw):
                return insert(c, h, k, **kw)

            def row(k, f="id"):
                return get(c, k, val(f), u)

            def change(k, id, **kw):
                t = T[k]
                c.execute(
                    t.update().where(t.c.hospital == h, t.c.id == id).values(**kw)
                )

            def save(k, **kw):
                if not x.get("id"):
                    return add(k, **kw)
                id = row(k).id
                change(k, id, **kw)
                return id

            def prefs(id, **kw):
                t = T["settings"]
                c.execute(t.delete().where(t.c.hospital == h, t.c.target == id))
                add("settings", target=id, data=json.dumps(kw))

            def invoice(patient, dep, lines, discount=0):
                amount = sum(v for _, v in lines) - discount
                check(amount >= 0, "Discount exceeds total")
                id = add(
                    "invoices",
                    patient=patient,
                    department=dep,
                    service=lines[0][0],
                    amount=amount,
                    discount=discount,
                    paid=0,
                    status="Pending" if amount else "Paid",
                )
                emit(c, h, "invoice.created", id)
                for label, v in lines:
                    add("invoice_items", invoice=id, service=label, amount=v)
                return id

            if action == "patient":
                permit("012")
                p = row("patients")
                fields = {
                    k: x[k]
                    for k in ("email", "gender", "blood", "address", "emergency")
                    if k in x
                }
                if i != 2:
                    fields.update({k: x[k] for k in ("history", "allergies") if k in x})
                check(
                    day("dob") <= today
                    and len(val("phone")) == 10
                    and val("phone").isdigit()
                )
                id = p.id
                change(
                    "patients",
                    id,
                    name=val("name"),
                    phone=val("phone"),
                    dob=day("dob"),
                    archived=num("archived", 0, 1),
                    **fields,
                )
            elif action == "document":
                permit("0134")
                p = row("patients", "patient")
                content = val("content")
                check(
                    len(content) < 3000000 and content.startswith("JVBER"),
                    "PDF only, max 2 MB",
                )
                pdf(content)
                if not db.demo:
                    content = storage(
                        "documents/" + h + "/" + db.uid() + ".pdf", content
                    )
                id = add(
                    "patient_documents", patient=p.id, name=val("name"), content=content
                )
            elif action == "doctor":
                permit("01")
                opening = num("opening", 0, 23)
                closing = num("closing", opening + 1, 24)
                weekdays = val("weekdays")
                check(set(weekdays) <= set("0123456"))
                id = save(
                    "doctors",
                    department=row("departments", "department").id,
                    name=val("name"),
                    specialty=val("specialty"),
                    fee=num("fee"),
                    opening=opening,
                    closing=closing,
                    weekdays=weekdays,
                )
                hours(x.get("overrides", ""))
                prefs(
                    id,
                    capacity=num("capacity", 1, 48),
                    overrides=x.get("overrides", ""),
                )
            elif action == "leave":
                permit("01")
                d = row("doctors", "doctor")
                a = T["appointments"].c
                check(
                    not c.scalar(
                        s.select(a.id).where(
                            a.doctor == d.id,
                            a.slot.startswith(day("day")),
                            a.status != "Cancelled",
                        )
                    ),
                    "Reschedule visits before adding leave",
                    409,
                )
                id = add("doctor_leaves", doctor=d.id, day=day("day"))
            elif action == "restore":
                permit("01")
                id = row("doctor_leaves").id
                c.execute(
                    T["doctor_leaves"].delete().where(T["doctor_leaves"].c.id == id)
                )
            elif action == "department":
                permit("01")
                if x.get("head"):
                    check(
                        row("doctors", "head").department == x.get("id"),
                        "Select a member of this department",
                    )
                id = save("departments", name=val("name"))
                check(val("status") in ["Active", "Inactive"])
                prefs(id, head=x.get("head", ""), status=val("status"))
            elif action in [
                "call",
                "skip",
                "recall",
                "start",
                "complete",
                "transfer",
                "prescribe",
            ]:
                permit("3" if action in ["prescribe", "start", "complete"] else "0123")
                q = row("queue_tokens")
                a = get(c, "appointments", q.appointment, u)
                check(a.slot[:10] == today, "Select today’s queue")
                d = get(c, "doctors", a.doctor, u)
                id = q.id
                if action == "prescribe":
                    check(q.status == "Consulting", "Start consultation first")
                    id = add(
                        "prescriptions",
                        patient=a.patient,
                        doctor=d.id,
                        medicine=row("medicines", "medicine").id,
                        dosage=val("dosage"),
                        frequency=val("frequency"),
                        duration=val("duration"),
                        instructions=val("instructions"),
                        status="Issued",
                    )
                else:
                    before, after = {
                        "call": ("Waiting", "Called"),
                        "skip": ("Called", "Skipped"),
                        "recall": ("Skipped", "Called"),
                        "start": ("Called", "Consulting"),
                        "complete": ("Consulting", "Completed"),
                        "transfer": ("Waiting", "Waiting"),
                    }[action]
                    check(q.status == before, "Queue changed", 409)
                    changes = {}
                    qt, at = T["queue_tokens"], T["appointments"]
                    active = (
                        s.select(qt.c.number)
                        .join(at)
                        .where(at.c.doctor == d.id, at.c.slot.startswith(today))
                    )
                    if action in ["call", "recall"]:
                        check(
                            not c.scalar(
                                active.where(qt.c.status.in_(["Called", "Consulting"]))
                            ),
                            "Doctor busy",
                            409,
                        )
                        if action == "call":
                            check(
                                c.scalar(
                                    active.where(qt.c.status == "Waiting").order_by(
                                        qt.c.number
                                    )
                                )
                                == q.number,
                                "Call the next token first",
                                409,
                            )
                    if action == "transfer":
                        new = row("doctors", "doctor")
                        check(
                            new.id != d.id and a.slot in slots(c, h, new, today),
                            "Destination unavailable",
                        )
                        change("appointments", a.id, doctor=new.id)
                        add(
                            "appointment_status_history",
                            appointment=a.id,
                            status="Transferred to " + new.name,
                        )
                    if action == "start":
                        changes["start"] = now()
                    if action == "complete":
                        add(
                            "consultations",
                            patient=a.patient,
                            doctor=d.id,
                            notes=val("notes"),
                            observations=val("observations"),
                        )
                        add("vital_signs", patient=a.patient, readings=val("readings"))
                        changes["end"] = now()
                        invoice(a.patient, d.department, [("Consultation", d.fee)])
                    change("queue_tokens", id, status=after, **changes)
                    change("appointments", a.id, status=after)
                    status(c, u, a.id, after)
            elif action == "reserve":
                from datetime import datetime, timedelta

                permit("012")
                expire(c, h)
                bed = row("beds", "bed")
                p = row("patients", "patient")
                check(bed.status == "Available" and not p.archived, "Unavailable", 409)
                id = add(
                    "reservations",
                    bed=bed.id,
                    patient=p.id,
                    expires=(
                        datetime.fromisoformat(now())
                        + timedelta(minutes=num("minutes", 1, 1440))
                    ).isoformat(),
                )
                change("beds", bed.id, status="Reserved")
            elif action in ["bed", "admit", "move", "discharge"]:
                expire(c, h)
                permit("0124")
                if action != "discharge":
                    bed = row("beds", "bed")
                    check(bed.status != "Occupied", "Bed occupied", 409)
                    rt = T["reservations"]
                    hold = (
                        c.execute(rt.select().where(rt.c.bed == bed.id))
                        .mappings()
                        .first()
                    )
                    if hold:
                        if action == "bed":
                            permit("012")
                            check(
                                val("status") == "Available",
                                "Cancel reservation before changing status",
                            )
                        else:
                            check(
                                hold.patient
                                == (
                                    val("patient")
                                    if action == "admit"
                                    else row("admissions").patient
                                ),
                                "Reserved for another patient",
                                409,
                            )
                        c.execute(rt.delete().where(rt.c.id == hold.id))
                if action == "bed":
                    check(
                        val("status")
                        in ["Available", "Reserved", "Cleaning", "Maintenance"]
                    )
                    id = bed.id
                    change("beds", id, status=val("status"))
                else:
                    if action != "admit":
                        admission = row("admissions")
                        check(not admission.released, "Already discharged", 409)
                        id = admission.id
                        change("beds", admission.bed, status="Cleaning")
                    if action == "discharge":
                        change("admissions", id, released=now())
                        add("discharges", admission=id, notes=val("notes"))
                        invoice(
                            admission.patient,
                            row("departments", "department").id,
                            [
                                ("Admission", num("admissionFee")),
                                ("Bed", num("bedFee")),
                            ],
                        )
                    else:
                        check(
                            bed.status in ["Available", "Reserved"],
                            "Bed unavailable",
                            409,
                        )
                        if action == "admit":
                            permit("012")
                            p = row("patients", "patient")
                            check(not p.archived)
                            profiles = T["profiles"].c
                            nurse = c.scalar(
                                s.select(profiles.id).where(
                                    profiles.hospital == h, profiles.role == roles[4]
                                )
                            )
                            id = add(
                                "admissions",
                                patient=p.id,
                                bed=bed.id,
                                nurse=nurse,
                                released="",
                            )
                        else:
                            change("admissions", id, bed=bed.id)
                        change("beds", bed.id, status="Occupied")
                        add("bed_allocations", admission=id, bed=bed.id)
            elif action == "supplier":
                permit("015")
                id = save("suppliers", name=val("name"), phone=val("phone"))
            elif action == "batch":
                permit("015")
                id = add(
                    "medicines",
                    name=val("name"),
                    generic=val("generic"),
                    category=val("category"),
                    manufacturer=val("manufacturer"),
                    supplier=row("suppliers", "supplier").id,
                    batch=val("batch"),
                    unit=val("unit"),
                    cost=num("cost"),
                    price=num("price"),
                    quantity=0,
                    threshold=num("threshold"),
                    expiry=day("expiry"),
                )
                add(
                    "medicine_batches",
                    medicine=id,
                    batch=val("batch"),
                    expiry=day("expiry"),
                )
            elif action == "threshold":
                permit("015")
                id = row("medicines").id
                change("medicines", id, threshold=num("threshold"))
            elif action in ["purchase", "withdraw", "dispense"]:
                permit("015")
                n = num("quantity", 1, 100000)
                if action == "dispense":
                    rx = row("prescriptions")
                    check(rx.status == "Issued", "Already dispensed", 409)
                    m = get(c, "medicines", rx.medicine, u)
                    check(m.expiry >= today, "Expired batch")
                    change("prescriptions", rx.id, status="Dispensed")
                    d = T["doctors"].c
                    dep = c.scalar(
                        s.select(d.department).where(d.hospital == h, d.id == rx.doctor)
                    )
                    invoice(
                        rx.patient,
                        dep,
                        [("Pharmacy " + m.name + " x " + str(n), n * m.price)],
                    )
                else:
                    m = row("medicines")
                id = m.id
                delta = n if action == "purchase" else -n
                check(m.quantity + delta >= 0, "Insufficient stock", 409)
                if action == "purchase":
                    order = add(
                        "purchase_orders", supplier=m.supplier, status="Received"
                    )
                    add("purchase_order_items", purchase=order, medicine=id, quantity=n)
                change("medicines", id, quantity=m.quantity + delta)
                add(
                    "stock_transactions",
                    medicine=id,
                    delta=delta,
                    reason=action + " " + x.get("id", "")
                    if action == "dispense"
                    else action,
                )
            elif action == "invoice":
                permit("012")
                id = invoice(
                    row("patients", "patient").id,
                    row("departments", "department").id,
                    [(val("service"), num("amount"))],
                    num("discount"),
                )
            elif action == "pay":
                permit("012")
                bill = row("invoices")
                amount = num("amount", 1, 2000000000)
                paid = bill.paid + amount
                check(paid <= bill.amount, "Payment exceeds outstanding balance", 409)
                id = bill.id
                add("payments", invoice=id, amount=amount, method=val("method"))
                change(
                    "invoices",
                    id,
                    paid=paid,
                    status="Paid" if paid == bill.amount else "Partial",
                )
            else:
                check(False, "Unknown action", 404)
            if action in ("admit", "discharge"):
                emit(
                    c,
                    h,
                    "patient.admitted" if action == "admit" else "patient.discharged",
                    id,
                )
            if action in ("dispense", "withdraw") and m.quantity + delta <= m.threshold:
                emit(c, h, "inventory.low_stock", id, id + today)
            return audit(c, u, action, id)
