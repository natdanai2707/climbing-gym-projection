# รายการคำนวณโครงสร้าง (สรุป) Active Space Hat Yai eco lean

มาตรฐาน: AISC 360-16 LRFD (วสท. 011038), ACI 318-19 (วสท.), มยผ. 1311-50 แรงลม, กฎกระทรวงฉบับที่ 6 (2527) น้ำหนักบรรทุกจร

## 1. โครงเหล็ก (จาก structure/out_eco ออกแบบแล้ว)

| กลุ่ม | หน้าตัด | UR | กรณีควบคุม |
|---|---|---|---|
| PUR | C150x75x20x3.2 | 0.945 | uplift 0.9D+1.6W (R-factor) |
| PUR9 | C200x75x25x4.5 | 0.818 | uplift 0.9D+1.6W (R-factor) |
| GIRT | C200x75x20x3.2 | 0.864 | suction (R-factor) |
| RIB_E | RHS150x75x3.2 | 0.842 | deflection total |
| RIB_X | RHS150x75x3.2 | 0.846 | deflection total |
| RIB_P | SHS75x75x2.3 | 0.717 | KL/r ≤ 200 |
| BD_J | BH300x125x6x12 | 0.923 | flexure 1.2D+1.6L |
| BD_G | BH375x200x6x10 | 0.928 | flexure 1.2D+1.6L |
| BD_S | BH250x100x6x8 | 0.932 | flexure 1.2D+1.6L |
| BD_C | BH200x200x4.5x10 | 0.468 | axial + bending |
| BD_P | SHS150x150x4.5 | 0.099 | axial |
| BD_BR | CHS139.8x4.5 | 0.803 | slenderness KL/r ≤ 200 |
| CM_J | BH250x100x4.5x6 | 0.836 | flexure 1.2D+1.6L (x 8.56, span 3.22) |
| CM_K | BH375x175x6x10 | 0.926 | y94.85 flexure |
| CM_K1 | BH400x150x6x8 | 0.882 | y91.67 flexure |
| CM_E | BH350x125x4.5x12 | 0.935 | y91.67 flexure |
| CM_N | BH300x125x4.5x6 | 0.871 | grid 5 flexure |
| CM_CS | SHS100x100x6 | 0.843 | axial + cap eccentricity |
| BR_B | BH225x100x4.5x6 | 0.922 | flexure 1.2D+1.6L |
| BR_J | BH150x100x4.5x6 | 0.447 | flexure 1.2D+1.6L |
| ST_STR | BH150x100x4.5x6 | 0.680 | deflection live |
| ST_LB | BH150x100x4.5x6 | 0.459 | flexure 1.2D+1.6L |
| ST_POST | SHS100x100x3.2 | 0.095 | axial |
| SP_COL | CHS165.2x7.1 | 0.716 | SP2 axial + overturning |
| SP_ARM | RHS150x50x2.3 | 0.847 | SP2 arm flexure |
| WP_G1 | BH225x150x4.5x8 | 0.867 | span 9.4 m wind + axial |
| WP_G8 | BH200x125x4.5x6 | 0.917 | span 7.6 m wind + axial |
| WP_G4 | BH200x125x4.5x8 | 0.938 | span 8.2 m wind + axial |
| WP_B | BH200x100x4.5x6 | 0.949 | span 7.2 m wind + axial |
| MF_HI_END_COL | BH600x150x6x10 | 0.904 | column N+M (H1-1) |
| MF_HI_END_RAF | H300x150x6.5x9 | 0.785 |  |
| MF_HI_COL | BH550x200x6x16 | 0.920 | column N+M (H1-1) |
| MF_HI_RAF | BH450x150x6x10 | 0.827 |  |
| MF_STEP_COL | H400x200x8x13 | 0.931 | drift |
| MF_STEP_RAF | H350x175x7x11 | 0.855 |  |
| MF_STEP_LRAF | H450x200x9x14 | 0.855 |  |
| MF_LO_MEZZ_COL | BH600x200x6x10 | 0.940 | column N+M (H1-1) |
| MF_LO_MEZZ_RAF | BH550x150x6x10 | 0.675 |  |
| MF_LO_COL | BH550x200x6x10 | 0.910 | column N+M (H1-1) |
| MF_LO_RAF | BH400x150x6x10 | 0.892 |  |
| MF_LO_END_COL | BH500x150x6x10 | 0.888 | column N+M (H1-1) |
| MF_LO_END_RAF | H300x150x6.5x9 | 0.824 |  |
| ROD_ROOF_HI | RB30 | 0.870 | tension (threaded) |
| ROD_ROOF_LO | RB20 | 0.877 | tension (threaded) |
| ROD_WALL_HI | CHS114.3x4.5 | 0.872 | compression diagonal (Lc = L/2) |
| ROD_WALL_LO | RB24 | 0.675 | tension (threaded) |
| STRUT_ROOF | CHS114.3x4.5 | 0.888 | KL/r ≤ 200 |
| STRUT_WALL | SHS125x125x4.5 | 0.865 | compression |
| EAVE_HI | CHS139.8x4.5 | 0.721 | compression |
| EAVE_LO | CHS139.8x4.5 | 0.940 | KL/r ≤ 200 |
| SAG | RB12 | 0.526 | tension gravity 1.2D+1.6Lr |
| MISC_HR | CHS48.6x3.2 | 0.309 | flexure point load |
| MISC_HP | SHS50x50x3.2 | 0.769 | cantilever flexure |
| MISC_HB | SHS50x50x3.2 | 0.558 | cantilever flexure |
| MISC_HI | RB16 | 0.580 | flexure 0.22 kN mid-span |
| BR_P | SHS100x100x3.2 | 0.357 | KL/r ≤ 200 |
| SP_TIE | SHS100x100x4.5 | 0.170 | KL/r ≤ 200 |
| SP_LND | RHS150x50x2.3 | 0.701 | A flexure (cantilever) |
| CY_P | SHS125x125x4.5 | 0.727 | KL/r ≤ 200 |
| CY_G | C150x50x20x3.2 | 0.770 | back flexure 1.6W |
| CY_R | SHS75x75x2.3 | 0.651 | axial + biaxial |
| CY_RB | RB12 | 0.388 | tension (threaded) |
| CY_PS | SHS75x75x2.3 | 0.353 | cantilever flexure 1.6W |

## 2. ส่วนขยายชั้นลอย F4 (ใหม่)

floor D 4.6 kPa (deck slab 2.6 + finish/MEP 1.0 + partitions 1.0), L 5.0 kPa, 1.2D+1.6L, L/360 live, L/240 total

| รหัส | รายการ | หน้าตัด | UR | หมายเหตุ |
|---|---|---|---|---|
| CM_J4 | ตงชั้นลอยส่วนขยาย x [10.66, 12.57, 14.49, 16.3] | BH250x125x4.5x9 | 0.909 |  Mu 66.4 φMn 73.1 |
| CM_E4 | คานขอบส่วนขยาย แนว y 101.95 (x 10.66 - 16.30) | BH350x150x4.5x9 | 0.922 |  Mu 116.8 φMn 126.6 |
| CM_N4 | คานแนว grid 5 (x 10.66 - เสา B/5) เพิ่มขนาดจาก BH300x125x4.5x6 | BH350x175x6x12 | 0.924 |  Mu 177.1 φMn 191.7 |
| MF_LO_MEZZ_COL+ | เสาโครงหลัก B/5 รับแรงเพิ่มจากคาน grid 5 | BH600x200x6x10 | 0.969 | ΔNu 58 kN (1.2D+1.6L), H1-1 จาก UR เดิม 0.94 Mu - φMn - |
| CM_C4 | เสาส่วนขยาย SHS ที่ (10.66, 101.95) และ (16.30, 101.95) | SHS100x100x6 | 0.317 | +0.05 สำหรับ eccentricity ของจุดต่อคาน (shear tab 100 มม.) Mu - φMn - |
| GR1-5 | ราวกันตกเพิ่ม ขอบชั้นลอยกริด 5 x 2.10-10.70 (เสา SHS50 @ ≤ 1.20 สูง 1.24 จากหลังคาน) | SHS50x50x3.2 | 0.769 | เหมือน MISC_HP ในโมเดล: Mu 1.79 / φMn 2.32 kNm, h 1.24 m Mu - φMn - |
| BR_B+GR | คาน B062 ขอบสะพานกริด 5 รับราวกันตกเพิ่ม | BH225x100x4.5x6 | 0.988 | ΔMu 2.6 kNm บวกกับ Mu วิกฤตของกลุ่ม (ปลอดภัย) Mu 39.7 φMn 40.2 |
| CM_K+GR | คาน B059/B060 กริด 5 รับราวกันตกเพิ่ม | BH375x175x6x10 | 0.941 | ΔMu 3.3 kNm บวกกับ Mu วิกฤตของกลุ่ม (ปลอดภัย) Mu 170.3 φMn 181.0 |

## 3. ฐานราก

เสาเข็ม I-0.22 ยาว 15 ม. รับน้ำหนักปลอดภัย 196 kN แรงถอน 49 kN [ASSUMED รอผลเจาะสำรวจดิน + ทดสอบเข็ม]; คอนกรีต f'c 24 MPa, เหล็ก SD40 fy 390 MPa, SR24; ฐานแผ่บนดินถมบดอัด qa 100 kPa [ASSUMED]; ACI 318-19 / วสท.

| ฐาน | เข็ม | ฐานราก L×B×D (ม.) | จำนวน | แรงต่อเข็มสูงสุด (kN) | ต่ำสุด | UR เข็ม | UR ฐาน | เหล็กเสริม |
|---|---|---|---|---|---|---|---|---|
| F1 | 8 | 3.00×1.40×0.90 | 4 | 71.0 | -44.7 | 0.912 | 0.301 | 12-DB16 ทางยาว ล่าง, DB16@0.20 ทางสั้น ล่าง (16 เส้น), DB12@0.20 บน 2 ทาง |
| F2 | 6 | 2.30×1.40×0.90 | 4 | 72.2 | -43.7 | 0.892 | 0.161 | 12-DB16 ทางยาว ล่าง, DB16@0.20 ทางสั้น ล่าง (12 เส้น), DB12@0.20 บน 2 ทาง |
| F3 | 2 | 1.30×0.60×0.60 | 11 | 101.1 | -8.1 | 0.516 | 0.108 | 4-DB16 ทางยาว ล่าง, DB16@0.20 ทางสั้น ล่าง (7 เส้น), DB12@0.20 บน 2 ทาง |
| F4 | 1 | 0.70×0.70×0.60 | 12 | 154.4 | 0.0 | 0.788 | 0.124 | 4-DB16 แต่ละทาง ล่าง + 4-DB12 บน |

| ฐานแผ่ | ขนาด (ม.) | จำนวน | UR แรงแบก |
|---|---|---|---|
| P1 | 0.90×0.90×0.50 | 2 | 0.872 |
| P2 | 0.80×0.80×0.50 | 8 | 0.767 |
| P3 | 0.70×0.70×0.40 | 1 | 0.940 |
| P4 | 0.60×0.60×0.40 | 14 | 0.851 |

| ตอม่อ | ขนาด (มม.) | จำนวน | เหล็ก |
|---|---|---|---|
| 1000×600 | 4 | 30-DB16 ปลอก RB9@0.15 |
| 1000×500 | 2 | 24-DB16 ปลอก RB9@0.15 |
| 900×500 | 6 | 22-DB16 ปลอก RB9@0.15 |
| 800×500 | 4 | 20-DB16 ปลอก RB9@0.15 |
| 600×500 | 4 | 14-DB16 ปลอก RB9@0.15 |
| 500×500 | 13 | 12-DB16 ปลอก RB9@0.15 |
| 500×400 | 1 | 10-DB16 ปลอก RB9@0.15 |
| 400×400 | 22 | 8-DB16 ปลอก RB9@0.15 |

| คานคอดิน | b×h | เหล็ก | Mu/φMn | Vu/φVc | UR |
|---|---|---|---|---|---|
| GB1 | 0.25×0.5 | 3-DB16 บน + 3-DB16 ล่าง RB9@0.20 | 69.9/88.9 | 50.6/69.2 | 0.786 |
| GB2 | 0.25×0.8 | 2-DB16 บน + 2-DB16 ล่าง + 2-DB12 กลาง RB9@0.20 | 68.2/102.7 | 49.4/116.0 | 0.664 |

พื้น slab on grade 0.15 ม. DB12@0.20 กลางความหนา UR 0.478 (พื้นวางบนดินถมบดอัด รับ 5 kPa + จุดยึด auto-belay 12 kN; เหล็กเสริมกันแตกร้าว ≥ 0.0018bh)
