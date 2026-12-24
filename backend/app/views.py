def queries(dialect):
    diff = (
        "(julianday(q.start)-julianday(q.created))*1440"
        if dialect == "sqlite"
        else "EXTRACT(EPOCH FROM (CAST(q.start AS timestamp)-CAST(q.created AS timestamp)))/60"
    )
    return {
        "daily_patient_visits": "SELECT a.hospital,substr(a.slot,1,10) AS day,count(*) AS visits FROM appointments a JOIN queue_tokens q ON q.appointment=a.id GROUP BY a.hospital,substr(a.slot,1,10)",
        "appointment_performance": "SELECT hospital,substr(slot,1,10) AS day,status,count(*) AS bookings FROM appointments GROUP BY hospital,substr(slot,1,10),status",
        "department_performance": "SELECT a.hospital,substr(a.slot,1,10) AS day,d.department,a.status,count(*) AS bookings FROM appointments a JOIN doctors d ON d.id=a.doctor GROUP BY a.hospital,substr(a.slot,1,10),d.department,a.status",
        "doctor_utilisation": "SELECT hospital,doctor,substr(slot,1,10) AS day,count(*) AS used_slots FROM appointments WHERE status<>'Cancelled' GROUP BY hospital,doctor,substr(slot,1,10)",
        "bed_occupancy": "SELECT hospital,ward,status,count(*) AS beds FROM beds GROUP BY hospital,ward,status",
        "inventory_consumption": "SELECT hospital,medicine,substr(created,1,10) AS day,-sum(delta) AS units FROM stock_transactions WHERE delta<0 GROUP BY hospital,medicine,substr(created,1,10)",
        "revenue_summary": "SELECT p.hospital,substr(p.created,1,10) AS day,i.department,sum(p.amount)/100.0 AS revenue_inr FROM payments p JOIN invoices i ON p.invoice=i.id GROUP BY p.hospital,substr(p.created,1,10),i.department",
        "patient_waiting_times": f"SELECT a.hospital,substr(a.slot,1,10) AS day,a.doctor,avg({diff}) AS wait_minutes,count(*) AS samples FROM queue_tokens q JOIN appointments a ON q.appointment=a.id WHERE q.start<>'' GROUP BY a.hospital,substr(a.slot,1,10),a.doctor",
        "no_show_analysis": "SELECT hospital,substr(slot,1,10) AS day,doctor,count(*) AS bookings,sum(CASE WHEN status='No Show' THEN 1 ELSE 0 END) AS missed FROM appointments GROUP BY hospital,substr(slot,1,10),doctor",
        "forecast_performance": "SELECT hospital,kind,category,period AS day,cast(actual AS float) AS actual,cast(predicted AS float) AS predicted FROM forecast_results",
    }
