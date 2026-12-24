# Portal guide

See README.md for credentials and startup. Choose the menu button to collapse navigation. Search by name or record ID. The Profile menu changes the theme. Alerts are computed from visible data and staff notices.

1. Reception opens Appointments to register, choose a doctor, select an available time and confirm. Reschedule requires a new free slot. Check in on the appointment date. Confirm a no-show manually only after the slot.
2. Administrators edit doctors, department status and head assignment. Weekday digits run from 0 for Monday to 6 for Sunday. Optional overrides such as 0=8-12,2=10-16 change hours on selected working days. Review existing bookings before reducing hours.
3. The assigned doctor opens OPD queue, calls the next token and starts consultation. Issue a prescription before completion. Enter observations and vital signs manually. The deterministic queue estimate is separate from Predict wait.
4. Pharmacy selects a batch on the issued prescription and enters a quantity. Review stock movement and expiry. Billing staff open an invoice to simulate payment. Enter rupees with up to two decimal places. Use Print for a browser PDF.
5. Choose an available bed, select Reserve bed and a patient and enter minutes. Cancel the reservation or admit that patient. Expiration is evaluated on refresh or allocation. Transfer or discharge under Admissions. Set released beds to Available after cleaning.
6. Patients can book on their dashboard and view linked records. Administrators can filter performance, inspect model scores, preview reports and review automation results. Super administrators can disable another account and publish staff notices.
7. The assistant only accepts operational topics. Conversation text remains in the current page. Export a summary before leaving. The server stores topic and source metadata only.
