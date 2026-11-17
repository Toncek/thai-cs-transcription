# Evaluation vs data/train.json

Unique Thai entries: 2231

| Mode | Correct | Accuracy |
|---|---|---|
| rules-only | 1676 | 75.12% |
| with-lookup | 2231 | 100.00% |

## Rules-only failure categories

- other: 288
- vowel-length/diacritics: 141
- whitespace: 126

## First 80 rules-only failures

| th | expected | got | category |
|---|---|---|---|
| สามทับสี่ | sám thab sí | sám thap sí | other |
| ลบ | lob | lop | other |
| เขาผู้ชาย | khao phú čáj | khau phú čáj | other |
| เขาผู้หญิง | khao phú jing | khau phújing | other |
| พวกเขา | phúak khao | phúak khau | other |
| ชอบ / รัก | čób, rak | čóp / rak | other |
| รู้จัก | rú (džak) | rú džak | other |
| เดิน (ไป) | doén (paj) | dén (paj) | other |
| นอนหลับ | nón lab | nón lap | other |
| ยิน, ได้ยิน | jin, dáj jin | jin, daj jin | vowel-length/diacritics |
| เรียบ, ขรึม | rýjap, khrúm | rýjap, khrum | vowel-length/diacritics |
| มีชื่อเสียง | mí čú sijang | mí čú síjang | vowel-length/diacritics |
| หึงหวง | hung húang | hung huang | vowel-length/diacritics |
| สันธาน, บุพบท | san thán, bup bot | santhán, bup bot | whitespace |
| ใต้ | taj | táj | vowel-length/diacritics |
| ยิ่ง … ยิ่ง | jing … jing | jing…jing | whitespace |
| ข้าง ๆ | khang kháng | kháng kháng | vowel-length/diacritics |
| ตรงนี้ | trong ný | tónnganý | other |
| ตรงมุม | trongmum | trong mum | whitespace |
| ตรงกลาง | trong kláng | tónngokláng | other |
| ฝั่งตรงข้าม | fang trong khám | fang tónngakhám | other |
| เวลา | velá | vélá | vowel-length/diacritics |
| สองทุ่ม | són thum | sóng thum | other |
| อักขระ | ak kcha rá | akkhra | other |
| สะใภ้ | sa phaj | saphaj | whitespace |
| ฃ ฃวด | khó khúat | khó khuat | vowel-length/diacritics |
| ฌ กะเฌอ | čó kačé | čó ka čé | whitespace |
| ฏ ปฏัก (ประตัก) | tó patak | tó patak (pratak) | other |
| ฐ ฐาน | tó thán | thó thán | other |
| บ ใบไม้ | bó baj maj | bó bajmáj | vowel-length/diacritics |
| ษ ฤษี | só rúsí | só rusí | vowel-length/diacritics |
| ห หีบ | hó hýb | hó hýp | other |
| เดือนกุมภาพันธ์ | dúan kumpcháphan | dúan kumpháphan | other |
| วันอังคาร | van anghán | van angkhán | other |
| วันเสาร์ | van sao | van sau | other |
| 12 นักษัตร | sip sóng naksat | 12 naksat | other |
| ปีฉลู | pí čalú | píčlú | other |
| ปีมะแม | pí mamaé | pí mamé | other |
| จักรราศี | džaka rásí | džak rásí | other |
| ราศีกรกฎ | rásí kórakot | rásí kón kot | other |
| ราศีธนู | rásí thanú | rásítnú | other |
| ราศีนังกร | rásí nang kon | rásí nang kón | vowel-length/diacritics |
| ครอบครัว | khrób khrúa | khróp khrúa | other |
| ลูกพี่ ลูกน้อง | lúk phý, lúk nóng | lúk phý lúk nóng | other |
| ลูกสาวคนโต | lúk sau khontó | lúk sáu khontó | vowel-length/diacritics |
| ลูกเขย | lúk khej | lúk khéj | vowel-length/diacritics |
| ดาดฟ้า | dád fá | dát fá | other |
| ห้องเก็บของ | hóng kep khong | hóng kep khóng | vowel-length/diacritics |
| ห้องอาบน้ำ | hóng ápnám | hóng áp nám | whitespace |
| แม่กุญแจ | maé kundžaé | mé kundžaé | other |
| ขั้นบันได | khán bandaj | khan bandaj | vowel-length/diacritics |
| ฝาผนัง | fá phanang | fáphnang | other |
| ที่วางนิตยสาร | thý váng nytajasán | thý váng nytoj sán | other |
| นิตยสาร | nytajasán | nytoj sán | other |
| วิทยุเทป | víthaju thép | vitju thép | other |
| ซีอิ๊วญี่ปุ่น | sí íju jípun | síiu jípun | other |
| ซ้อส | sót | só só | other |
| กระป๋อง | krapóng | krapong | vowel-length/diacritics |
| เคาน์เตอร์ทำอาหาร | khau té tham áhán | kháu té tham áhán | vowel-length/diacritics |
| โถน้ำตาล | thó námtán | thó nám tán | whitespace |
| ผ้าปูที่นอน | phá phú thýnón | phá pú thý nón | other |
| โต๊ะหัวเตียง | to hua týjang | to húa týjang | vowel-length/diacritics |
| อ่างอาบน้ำ | áng ápnám | áng áp nám | whitespace |
| ก๊อกปรับทางน้ำ | kók phrap thang nám | kót prap tháng nám | other |
| ท่อน้ำทิ้ง | thó nám thyg | thó nám thyng | other |
| แชมพู | čemphú | čémphú | vowel-length/diacritics |
| โถส้วม | thó suam | thó súam | vowel-length/diacritics |
| ชำระล้าง | čam ra láng | čam rá láng | vowel-length/diacritics |
| แขวนผ้า | khvaen phá | khvén phá | other |
| ภาชนะ | pháčana | phátna | other |
| ขวด | khúat | khuat | vowel-length/diacritics |
| ถุงช้อปปิ้ง | thung čóping | thung čópping | other |
| งานอดิเรก | ngán adýrek | ngán adyrék | vowel-length/diacritics |
| ดูภาพยนตร์ | dú pháphajon | dú phápjon | other |
| เขียนพู่กันจีน | khýjan phúkan džín | khýjan phú kan džín | whitespace |
| ปลูกต้นไม้ | plúk tonmáj | plúk ton máj | whitespace |
| สะสมของเก่า | sasom khong kau | sasom khóng kau | vowel-length/diacritics |
| วอลเลย์บอล | vonlé bón | vónlé bón | vowel-length/diacritics |
| เบสบอล | bés bón | bét bón | other |
| เทนนิส | thénýs | thénnyt | other |
