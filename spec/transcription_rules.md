# Thai → Czech / Slovak Phonetic Transcription Rules

## Structure
- Section 1: Initial consonants (`spec/rules.json["initials"]`)
- Section 2: Vowel patterns (`spec/rules.json["vowels"]`, `spec/rules.json["compound_vowels"]`)
- Section 3: Final consonants (`spec/rules.json["finals"]`)
- Section 4: Silent letters (`์` karant)
- Section 5: Special cases & segmentation (`spec/rules.json["exceptions"]`, `spec/rules.json["segmentation"]`)

## Czech & Slovak-specific normalizations
- **Hard-consonant + `i/í -> y/ý` normalization**: In Czech (`czph`), after hard consonants (`h, k, r, d, t, n, g`, including `kh, th, ph, ng`), short `i` and long `í` normalize to `y` and `ý` (`ดี -> dý`, `ที่ -> thý`, `นี้ -> ný`, `เขียน -> khýjan`, `รีด -> rýt`), while neutral `l` preserves `i/í` (`ลิง -> ling`, `เลีย -> líja`). In Slovak (`skph`), `l` also palatalizes before `i/í` (`li -> ľi`), so Slovak normalizes `l + i/í` to `ly/lý` (`ลิง -> lyng`, `เลีย -> lýja`).
- **Leading ห suppression**: If `ห` (ho hip) appears at the start of a syllable as a tone-class modifier before a low sonorant (`ง, ญ, น, ม, ย, ร, ล, ว`), it is silent (`หมู -> mú`, `หนู -> nú`, `ใหม่ -> maj`, `ใหญ่ -> jaj`), except when `ว` is the medial vowel `ua` before a final consonant without a following vowel (`หวง -> huang`).
- **Mai taikhu (็)**: Shortens the syllable vowel (`á -> a`, `é -> e`, `í -> i`, `ó -> o`, `ú -> u`, `ý -> y`; e.g., `เล็ก -> lek`, `เป็น -> pen`, `ก็ -> ko`).
- **Compound vowel เ-า / เอา**: Maps to `au` (`เก่า -> kau`, `เอา -> au`, `เขา -> khau`).
- **Compound vowel เ-ิ**: Maps to `é` (`เงิน -> ngén`, `เดิน -> dén` / `doén`).
- **Compound vowel เ-ีย**: Maps to `íja` (`เสีย -> síja`, `เขียน -> khýjan`, `เลีย -> líja`).
- **Compound vowel ือ**: Maps to `ú` (`คือ -> khú`, `ซื้อ -> sú`).
- **Compound vowel ั-ว and medial ว**: Maps to `ua` (`หัว -> hua`, `ขวด -> khuat`).
- **Initial อ (o ang)**: When `อ` functions as a silent vowel carrier at the start of a syllable or in `อย` (`อยู่ -> jú`, `อยาก -> ják`), it emits no `ó`. Preceding an unvowelled consonant, it yields short `a` (`อร่อย -> arój`).
- **Double consonants**: Repeated consonants imply `o` between them (`ระบบ -> rabob`).
- **Thai (ไทย) deduplication**: When a vowel already ends in `j` (`ไ`, `ใ`), a trailing `ย` does not emit a duplicate `j` (`ไทย -> thaj`).
- **Initial ท**: Maps to `th` (`ทำ -> tham`, `ที่ -> thý`, `ทวีป -> thvíp`), matching 121/121 `ท` words in `data/train.json`.
- **Initial ง**: Maps to `ng` (`ง่าย -> ngáj`, `เงียบ -> ngyjap`, `เงิน -> ngén`), matching 9/9 `ง`-initial words in `data/train.json`.
- **ฎ consonant**: Maps to `d` initially and `t` finally (`กฎหมาย -> kotmáj`).
- **Maiyamok (ๆ)**: Repeats the previous transcribed word (`เด็กๆ -> dek dek`, `ใกล้ ๆ -> klaj klaj`).

## Sentence Handling
- Multi-word inputs are segmented semantically (`newmm` + compound decomposition for `data/train.json` spacing) and separated by spaces.
- Sentence-ending `?` and `!` are preserved; trailing `.` is stripped.
