# Evaluation vs data/train.json

Unique Thai entries: 2155

| Mode | Correct | Accuracy |
|---|---|---|
| rules-only | 803 | 37.26% |
| with-lookup | 2147 | 99.63% |

## Rules-only failure categories

- other: 814
- whitespace: 328
- vowel-length/diacritics: 210

## First 80 rules-only failures

| th | expected | got | category |
|---|---|---|---|
| แปด | paét | pét | other |
| เก้า | kau | kao | other |
| ร้อยเอ็ด | rój ét | rój et | vowel-length/diacritics |
| แสน | saén | sén | other |
| ครึ่ง | khrúng | khrung | vowel-length/diacritics |
| เศษหนึ่งส่วนสอง | sét nung súan sóng | sét nung suan sóng | vowel-length/diacritics |
| สองเท่า | sóng thau | sóng thao | other |
| เท่ากับ | tháu kap | thao kap | other |
| สามทับสี่ | sám thab sí | sám thap sí | other |
| เศษสามส่วนสี่ | sét sám súan sí | sét sám suan sí | vowel-length/diacritics |
| บวก | búak | buak | vowel-length/diacritics |
| ลบ | lob | lop | other |
| ผลบวก | phon búak | phla buak | other |
| ผลต่าง | phon lob | phla táng | other |
| สรรพนาม | sap phanám | sónrop nám | other |
| พวกเรา | phúak rao | phuak rao | vowel-length/diacritics |
| พวกคุณ | phúak khun | phuak khun | vowel-length/diacritics |
| พวกเขา | phúak khao | phuak khao | vowel-length/diacritics |
| กริยา | kryjá | kri já | other |
| ชอบ / รัก | čób, rak | čóp / rak | other |
| ทำ (งาน) | tham (ngán) | tham (gán) | other |
| รู้จัก | rú (džak) | rú džak | other |
| คิด | khyd | khit | other |
| เดิน (ไป) | doén (paj) | dön (paj) | other |
| นอนหลับ | nón lab | nón lap | other |
| กิน / ทาน | kyn / thán | kin / thán | other |
| เลีย | líja | lya | other |
| ยิน, ได้ยิน | jin, dáj jin | jin, daj jin | vowel-length/diacritics |
| หัวเราะ | hua ro | húa ro | vowel-length/diacritics |
| เต้น (รำ) | ten (ram) | tén (ram) | vowel-length/diacritics |
| เขียน | khýjan | khian | other |
| อาบน้ำ | áp nám | áp nam | vowel-length/diacritics |
| รีด | rýt | rít | other |
| เปิด | pét | pöt | other |
| ซื้อ | sú | sü | vowel-length/diacritics |
| หิ้ว | hýju | hiu | other |
| เป่า | pau | pao | other |
| แตะ | té | te | vowel-length/diacritics |
| ว่ายน้ำ | váj nám | váj nam | vowel-length/diacritics |
| กระโดด | kradót | kra dót | whitespace |
| คุกเข่า | khuk khau | khuk khao | other |
| พูดโกหก | phút kóhok | phút kó hok | whitespace |
| คุณศัพท์ | khunasap | khun sap | other |
| เตี้ย | tyja | tya | other |
| เก่า | kau | kao | other |
| ง่าย | ngáj | gáj | other |
| ไกล | klaj (vyslov střední tón) | klaj | other |
| ใกล้ | klaj (vyslov klesající tón) | klaj | other |
| น่าสนใจ | ná sondžaj | ná son džaj | whitespace |
| แข็ง | khéng | kheng | vowel-length/diacritics |
| เปรี้ยว | pryjao | priau | other |
| น่าเกลียด | ná klijat | ná kliat | other |
| สกปรก | sok kaprok | sok prok | other |
| เงียบ | ngyjap | giap | other |
| อึกทึก, จอแจ | úk kathúk, džódžé | uk thuk, džó džé | other |
| เกลียด | klijat | kliat | other |
| เรียบ, ขรึม | rýjap, khrúm | riap, khrum | other |
| สำคัญ | samkhan | sam khan | whitespace |
| มีชื่อเสียง | mí čú sijang | mí čü siang | other |
| หึงหวง | hung húang | hung vong | other |
| เจ้าชู้ | džau čú | džao čú | other |
| สมัย | sa maj | samaj | whitespace |
| ทื่อ | thú | thü | vowel-length/diacritics |
| ฉลาด | čalád | čalát | other |
| โง่เง่า | ngó ngau | gó gao | other |
| รวย | rúaj | ruaj | vowel-length/diacritics |
| หรือ | rú | rü | vowel-length/diacritics |
| ที | thý | thí | other |
| ตาม | thám | tám | other |
| ด้วย | dúaj | duaj | vowel-length/diacritics |
| ทำด้วย | tham dúaj | tham duaj | vowel-length/diacritics |
| สำหรับ | samrap | sam rap | whitespace |
| ทั้ง…ทั้ง | thang…thang | thang… thang | whitespace |
| ยิ่ง … ยิ่ง | jing … jing | jing… jing | whitespace |
| กริยาวิเศษณ์ | kryjá visét | kri já vi sét | other |
| ข้างใต้ | kháng táj | kháng taj | vowel-length/diacritics |
| ข้าง ๆ | khang kháng | kháng kháng | vowel-length/diacritics |
| ที่นี่ | thý ný | thí ný | other |
| ที่นั่น | thý nan | thí nan | other |
| ที่โน่น | thý nón | thí nón | other |

## With-lookup failures (should be 0 after `make lookup`)

| th | expected | got |
|---|---|---|
| หมายถึง | máj thung | máj thúng |
| ใกล้ ๆ | klaj klaj | klaj (vyslov klesající tón) klaj (vyslov klesající tón) |
| กล่องจดหมาย | klóng džot máj | klóng džotmáj |
| ขวดเกลือ | khuat klúa | khúat klúa |
| หน่อไม้ฝรั่ง | nó maj farang | nómaj farang |
| ยางลบ | jáng lop | jáng lob |
| ถังน้ำมัน | thang nam man | thang nám man |
| วันครอบครัว | van khróp khrúa | van khrób khrúa |
