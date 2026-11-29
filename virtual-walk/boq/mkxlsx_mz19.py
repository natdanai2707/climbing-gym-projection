# boq_mz19.json -> ActiveSpace_BOQ_mz19.xlsx (sheets are imported into the Sheets artifact next to the 27 Nov sheets)
import json,os
from openpyxl import Workbook
from openpyxl.styles import PatternFill,Alignment,Font
from openpyxl.utils import get_column_letter as L
H=os.path.dirname(os.path.abspath(__file__)); B=json.load(open(os.path.join(H,'boq_mz19.json'))); rows=B['rows']; n=len(rows)
wb=Workbook(); HF=PatternFill('solid',fgColor='F3F3F3'); WR=Alignment(wrap_text=True,vertical='top'); TOP=Alignment(vertical='top')
def table(ws,head,data,widths,wrap=(),fmt={},bold_last=False):
    ws.append(head)
    for c in range(1,len(head)+1): ws.cell(1,c).fill=HF
    for r in data: ws.append(r)
    for i,w in enumerate(widths,1): ws.column_dimensions[L(i)].width=w
    for r in ws.iter_rows(min_row=2,max_row=ws.max_row):
        for c in r:
            c.alignment=WR if c.column in wrap else TOP
            if c.column in fmt: c.number_format=fmt[c.column]
    if bold_last:
        for c in range(1,len(head)+1): ws.cell(ws.max_row,c).font=Font(bold=True)
    ws.freeze_panes='A2'
Q="BOQ_mz19"; R0,R1=2,n+1; rg=lambda c:f"{Q}!${c}${R0}:${c}${R1}"
# 1 summary by trade
ws=wb.active; ws.title='สรุป_mz19'; inv=['เจ้าของที่ดิน','บริษัทยิมผา','ผู้เช่า Edge']
data=[]
for i,(k,name) in enumerate(B['trades'].items()):
    r=i+2
    data.append([name]+[f'=SUMIFS({rg("I")},{rg("B")},$A{r},{rg("F")},{L(j)}$1)' for j in (2,3,4)]+[f'=SUM(B{r}:D{r})',f'=SUMIFS({rg("K")},{rg("B")},$A{r})',f'=E{r}-F{r}',
        f'=COUNTIFS({rg("B")},$A{r},{rg("G")},"",{rg("H")},"",{rg("D")},">0")',f'=COUNTIFS({rg("B")},$A{r},{rg("D")},">0")'])
nt=len(B['trades']); fr=nt+2
data.append(['รวมเฉพาะรายการที่มีราคา (ไม่รวม VAT)']+[f'=SUM({L(j)}2:{L(j)}{fr-1})' for j in range(2,10)])
table(ws,['หมวดงาน']+inv+['รวม mz19','รวมฉบับ 27 พ.ย.','ส่วนต่าง','รายการยังไม่มีราคา','จำนวนรายการ'],data,[34,16,16,16,16,16,14,14,12],fmt={j:'#,##0' for j in range(2,8)},bold_last=True)
# 2 BOQ
ws=wb.create_sheet(Q)
head=['รหัส','หมวดงาน','รายการ','ปริมาณ','หน่วย','ผู้ลงทุน','ค่าวัสดุ/หน่วย','ค่าแรง/หน่วย','รวมเงิน (บาท)','ปริมาณฉบับ 27 พ.ย.','รวมเงินฉบับ 27 พ.ย.','ส่วนต่างเงิน','การเปลี่ยนแปลง','ขั้นก่อสร้าง','สเปก','โซน','สถานะ','ที่มาปริมาณ','ที่มาราคา','หมายเหตุ']
data=[[r['id'],r['trade'],r['item'],r['qty'],r['unit'],r['investor'],r['mat'],r['lab'],f'=D{i}*(G{i}+H{i})',r['q27'],r['t27'] or 0,f'=I{i}-K{i}',r['chg'],r['step'],r['spec'],r['zone'],r['status'],r['src'],r['psrc'],r['note']] for i,r in enumerate(rows,2)]
table(ws,head,data,[8,26,46,11,8,15,13,13,15,14,15,14,14,10,44,12,13,18,34,56],wrap=(3,15,19,20),fmt={4:'#,##0.00',7:'#,##0.00',8:'#,##0.00',9:'#,##0',10:'#,##0.00',11:'#,##0',12:'#,##0'})
for i in range(2,n+2): ws.cell(i,1).number_format='@'
# 3 budget per construction step
ws=wb.create_sheet('ขั้นก่อสร้าง_mz19'); S=B['steps']
data=[[s['n'],s['name'],f'=SUMIFS({rg("I")},{rg("N")},A{i})',f'=SUM(C$2:C{i})',f'=SUMIFS({rg("K")},{rg("N")},A{i})',f'=C{i}-E{i}',s['desc']] for i,s in enumerate(S,2)]
data.append(['','รวม',f'=SUM(C2:C{len(S)+1})','',f'=SUM(E2:E{len(S)+1})',f'=SUM(F2:F{len(S)+1})',''])
table(ws,['ขั้น','งาน','งบขั้นนี้ mz19','สะสม','งบขั้นนี้ ฉบับ 27 พ.ย.','ส่วนต่าง','รายละเอียด'],data,[6,42,16,16,18,14,90],wrap=(7,),fmt={3:'#,##0',4:'#,##0',5:'#,##0',6:'#,##0'},bold_last=True)
# 4 steel by system (BOM)
ws=wb.create_sheet('เหล็ก_BOM'); st=[r for r in rows if r['t']=='05' and r['chg']=='ใหม่' and r['unit']=='กก.']
data=[[r['id'],r['item'],r['spec'],r['qty'],f'=D{i}/1000',r['step']] for i,r in enumerate(st,2)]
data.append(['','รวมเหล็กโครงสร้างตาม BOM (ไม่รวมน็อตและรอยเชื่อมราว 1.5%)','',f'=SUM(D2:D{len(st)+1})',f'=SUM(E2:E{len(st)+1})',''])
data.append(['','ค่าประมาณเดิมในฉบับ 27 พ.ย.','',70886,70.886,''])
table(ws,['รหัส','ระบบ','หน้าตัด / รายละเอียด','น้ำหนัก (กก.)','ตัน','ขั้นก่อสร้าง'],data,[8,52,60,14,10,12],wrap=(2,3),fmt={4:'#,##0',5:'0.00'})
# 5 assumptions
ws=wb.create_sheet('สมมติฐาน_mz19')
table(ws,['ข้อ','สมมติฐานและขอบเขต'],[[i,a] for i,a in enumerate(B['assumptions'],1)],[6,120],wrap=(2,))
wb.save(os.path.join(H,'ActiveSpace_BOQ_mz19.xlsx')); print('rows',n,'steel rows',len(st))
