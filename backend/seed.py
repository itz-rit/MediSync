from app.db import *
import random
from datetime import timedelta
def seed(c, catalog=None):
 assert demo
 if c.scalar(s.select(T['hospitals'].c.id)):return
 r=random.Random(42)
 h=uid()
 c.execute(T['hospitals'].insert().values(id=h,name='Meridian Hospital'))
 def add(k,**kw):return insert(c,h,k,**kw)
 def date(days):return (datetime.fromisoformat(now())-timedelta(days=days)).date().isoformat()
 def person(i):return 'Aarav Mira Ananya Arjun Kabir Ishaan Priya Tara Riya Neha Vikram Dev Nisha Aditya Asha'.split()[i%15]+' '+'Mehta Singh Joshi Sharma Nair Patel Bose Verma Iyer Das Rao Khan Gupta'.split()[(i//15)%13]
 deps=[add('departments',name=n) for n in 'Cardiology Neurology Orthopaedics Paediatrics Dermatology Oncology Ophthalmology General ENT Gynaecology'.split()]
 catalog=catalog or {}
 docs=[add('doctors',name='Dr. '+person(i+34),department=d,specialty='Consultant',fee=catalog.get(i%10,60000),opening=8,closing=20,weekdays='0123456') for i,d in enumerate(deps*3)]
 for i in range(50):add('staff',name=person(100+i),job=r.choice(['Nurse','Technician','Coordinator']),department=r.choice(deps))
 pts=[add('patients',name=person(i),dob=f'{r.randint(1945,2019)}-05-14',gender='Unspecified',phone=f'000000{i:04}',email=f'p{i}@example.invalid',blood='',emergency='',history='',allergies='',address='',archived=0,created=date(r.randint(366,720))+'T09:00:00') for i in range(1000)]
 for i,role in enumerate(roles):
    p=add('profiles',name=role,role=role,subject=uid(),doctor=docs[0] if i==3 else None,patient=pts[0] if i==6 else None)
    if i==4:nurse=p
 used=set()
 for i in range(5060):
    while True:
        day=r.randint(1,365) if i<5000 else 0
        j=r.randrange(30)
        slot=date(day)+f'T{r.randrange(8,20):02}:{r.choice(["00","30"])}'
        if (slot,j) not in used and (slot,i%1000,'patient') not in used:break
    used.add((slot,i%1000,'patient'))
    used.add((slot,j))
    pt=pts[i%1000]
    status=r.choices(['Completed','Cancelled','No Show'],[80,8,12])[0] if day else 'Confirmed'
    a=add('appointments',patient=pt,doctor=docs[j],slot=slot,status=status,created=slot+':00')
    if status=='Completed':
        t=datetime.fromisoformat(slot)
        start=t+timedelta(minutes=r.randrange(2,38))
        add('queue_tokens',appointment=a,number=i+1,status=status,priority=0,created=t.isoformat(),start=start.isoformat(),end=(start+timedelta(minutes=r.randrange(8,28))).isoformat())
        if i<2500:
            amount=r.randrange(5,45)*10000
            paid=amount if r.random()<.86 else 0
            inv=add('invoices',patient=pt,department=deps[j%10],amount=amount,paid=paid,discount=0,status='Paid' if paid else 'Pending',service='Consultation',created=slot+':00')
            if paid:add('payments',invoice=inv,amount=paid,method='UPI',created=slot+':00')
 wards=[add('wards',name=w) for w in 'General Private ICU Emergency Paediatric Maternity'.split()]
 for i in range(100):
    b=add('beds',ward=wards[i%6],name=f'B-{i+1:03}',status='Occupied' if i<73 else 'Available')
    for j in range(5):
        days=j*70+6
        add('admissions',bed=b,patient=pts[j*100+i],nurse=nurse,created=date(days)+'T10:00:00',released='' if j==0 and i<73 else date(days-4)+'T12:00:00')
 sup=add('suppliers',name='Demo Medical Supply',phone='0000000000')
 for i in range(150):
    qty=r.randrange(1,220)
    deltas=[-r.randrange(1,16) for _ in range(19)]
    m=add('medicines',name=f'Product {i+1:03}',generic='Synthetic',category='Demo',manufacturer='Demo',supplier=sup,batch=f'M{i}',unit='Pack',cost=5000,price=8000,quantity=qty,threshold=20,expiry=date(-r.randrange(1,600)))
    for j,x in enumerate([qty-sum(deltas)]+deltas):add('stock_transactions',medicine=m,delta=x,reason='Synthetic',created=date(365-j*19)+'T10:00:00')
if __name__=='__main__':
 with engine.begin() as c:seed(c)
