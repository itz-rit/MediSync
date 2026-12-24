"""Build a four-page static design proof from the real ten-sheet synthetic workbook."""
from pathlib import Path
from collections import Counter
from openpyxl import load_workbook
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
root=Path(__file__).parent
book=load_workbook(root/'datasets/MediSync.xlsx',read_only=True,data_only=True)
def read(name):
 it=book['vw_'+name].values
 keys=next(it)
 return [dict(zip(keys,row)) for row in it]
def group(rows,dimension,measure):
 result=Counter()
 for r in rows:
    key=r[dimension] if dimension!='day' else r[dimension][:7]
    result[key]+=r[measure]
 return result
def total(rows,k):return sum(r[k] for r in rows)
def names(counter,prefix):
 return {prefix+' '+k[:6]:v for k,v in counter.most_common(8)}
pdf=Canvas(str(root/'Report-preview.pdf'),pagesize=(1000,640))
navy='#0B2741'
blue='#1378A6'
teal='#008578'
def rect(x,y,w,h,color):
 pdf.setFillColor(HexColor(color));pdf.roundRect(x,y,w,h,6,fill=1,stroke=0)
def text(x,y,t,size=12,color=navy,bold=False,right=False):
 pdf.setFillColor(HexColor(color));pdf.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
 (pdf.drawRightString if right else pdf.drawString)(x,y,str(t))
def page(n,title,cards):
 rect(0,0,1000,640,'#F1F6FA')
 rect(0,542,1000,98,navy)
 text(36,605,'MEDISYNC AI     /     MERIDIAN HOSPITAL',11,'#70DECE',True)
 text(36,563,title,25,'#FFFFFF',True)
 text(960,575,f'{n:02}  /  04',14,'#FFFFFF',True,True)
 for i,(label,value) in enumerate(cards):
    x=36+234*i
    rect(x,435,222,85,'#FFFFFF')
    text(x+14,493,label)
    text(x+14,456,value,21,teal,True)
 text(36,18,'Synthetic data   /   All dates   /   Static report design preview',10)
 text(959,18,'MediSync   ·   Operations',10,navy,True,True)
def bars(col,title,values,format=',.0f'):
 x=36+468*col
 rect(x,43,456,370,'#FFFFFF')
 text(x+18,383,title,15,navy,True)
 for i,(k,v) in enumerate(values.items()):
    y=352-i*23
    text(x+18,y,k,10)
    rect(x+128,y-1,205*v/max(1,max(values.values())),10,teal if col else blue)
    text(x+436,y,f'{v:{format}}',10,navy,True,True)
def trend(rows,key):return dict(sorted(group(rows,'day',key).items())[-13:])
vis=read('daily_patient_visits')
ap=read('appointment_performance')
dep=read('department_performance')
doc=read('doctor_utilisation')
bed=read('bed_occupancy')
inv=read('inventory_consumption')
rev=read('revenue_summary')
wait=read('patient_waiting_times')
miss=read('no_show_analysis')
forecast=read('forecast_performance')
status=group(ap,'status','bookings')
beds=group(bed,'status','beds')
revenue=total(rev,'revenue_inr')
page(1,'Executive Hospital Overview',[('Patient visits',f"{total(vis,'visits'):,}"),('Revenue in INR',f'{revenue:,.0f}'),('Occupied beds',f"{beds['Occupied']/sum(beds.values()):.1%}"),('Missed bookings',f"{total(miss,'missed')/total(miss,'bookings'):.1%}")])
bars(0,'Patient visits by month',trend(vis,'visits'))
bars(1,'Departments by bookings',names(group(dep,'department','bookings'),'Dept'))
pdf.showPage()
page(2,'Patient and Appointment Analytics',[('Bookings',sum(status.values())),('Completed',status['Completed']),('Cancelled',status['Cancelled']),('Mean wait',f"{sum(r['samples']*r['wait_minutes'] for r in wait)/total(wait,'samples'):.1f} min")])
bars(0,'Appointment status',status)
bars(1,'Used half-hour slots by doctor',names(group(doc,'doctor','used_slots'),'Doctor'))
pdf.showPage()
s=[abs(r['actual']-r['predicted']) for r in forecast if r['kind']=='demand7']
page(3,'Resource and Inventory Analytics',[('Physical beds',sum(beds.values())),('Available beds',beds['Available']),('Units consumed',f"{total(inv,'units'):,}"),('7-day MAE · sample',f'{sum(s)/len(s):.2f} units' if s else 'Unavailable')])
bars(0,'Stock consumption by month',trend(inv,'units'))
bars(1,'Bed status at export',beds)
pdf.showPage()
by=group(rev,'department','revenue_inr')
monthly=trend(rev,'revenue_inr')
page(4,'Financial Performance',[('Collected INR',f'{revenue:,.0f}'),('Departments paid',len(by)),('Top month',max(monthly,key=monthly.get)),('Top month INR',f'{max(monthly.values()):,.0f}')])
bars(0,'Monthly receipts in INR',monthly)
bars(1,'Department receipts in INR',names(by,'Dept'))
pdf.showPage()
pdf.save()

