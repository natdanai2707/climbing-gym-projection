# STATUS: ชุดแบบก่อสร้าง eco lean (For Construction)

> รายงานเช้าจะอยู่ส่วนบนสุดของไฟล์นี้เมื่องานเสร็จ

## ขั้นตอน (อัปเดตทุกขั้น)
| ขั้น | สถานะ | หมายเหตุ |
|---|---|---|
| 1 ตรวจ input | เสร็จ | build_eco.py rebuild ได้ geo.json + geo.bin byte-identical (BIN_MATCH, JSON_MATCH); grid y 67.75..117.25, x -4.84 / 16.86 ตรง; structure/out_eco มีผล lean แล้ว (ur max 0.949, 54.9 t) ไม่ต้องรัน brief ขั้น 3-5 |
| 2 ข้อมูลกลาง project.yaml | เสร็จ | data/project.yaml + tools/proj.py |
| 3 คำนวณ E / SN / สรุป S | เสร็จ | calc/S_calc, E_calc, SN_calc (.json + .md) |
| 4 สร้างแผ่นแบบ | เสร็จ | 53 แผ่น, check_all 0 |
| 5 check_all + review loop | กำลังทำ | รอบ 1: 27 ข้อ / รอบ 2: 72 ข้อ / รอบ 3: 66 ข้อ แก้แล้วเกือบทั้งหมด BLOCKED 1 (SP1 ลูกตั้ง) / รอบ 4: 36 ข้อ (A 13 / S 5 / E-SN 18) แก้แล้ว 33 บางส่วน 3 / รอบ 5: 46 ข้อ แก้แล้ว 41 บางส่วน 5 / รอบ 6: S 11+ / E-SN 8+ / A-G 14 แก้แล้วเกือบทั้งหมด BLOCKED B1 B2 / รอบ 7: S 11 / E-SN 14 / A-G 15 แก้แล้วทั้งหมด / รอบ 8: S 8 / A-G 9 / E-SN 10 แก้ทั้งหมด / รอบ 9: S 9 / A-G 10 / E-SN 9 แก้ทั้งหมด / รอบ 10: S 8 / A-G 8 / E-SN 6 แก้ทั้งหมด / รอบ 11: S 11 / A-G 11 / E-SN 8 แก้ทั้งหมด + ตามแก้ 7 ข้อ / รอบ 12: S 6 / A-G 7 / E-SN 4 แก้ทั้งหมด (ไม่มี UR > 1) / รอบ 13: S 3+1 / A-G 7 / E-SN 6 แก้ทั้งหมด (บิด GB2 A UR 1.5 แก้เป็น 0.74) / รอบ 14 กำลังตรวจ / รอบสะอาดติดกัน 0 |
| 6 รายงานเช้า | รอ | |

## วิธีรันใหม่
```
cd virtual-walk/cd_eco/tools && python3 build_all.py
```
