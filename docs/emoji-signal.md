# Emoji và emoticon là tín hiệu, không phải rác

Ngày: 2026-12-10 16:10
Quyết định: **không strip emoji, không strip emoticon text** trong bất kỳ tầng nào.

## 1. Đo trên 119 comment đã gán nhãn

| Nhóm | Số comment | Tỉ lệ toxic |
|---|---|---|
| Có **emoji Unicode** (😂 😭 🥰 🙃 🗿...) | 31 | **74,2 %** |
| Có **emoticon text** (`=))` `:))` `:v`) | 17 | **88,2 %** |
| Không có tín hiệu nào | 71 | **32,4 %** |

Chênh lệch giữa nhóm có emoticon text và nhóm không có gì là **55,8 điểm phần trăm**. Đây là tín hiệu mạnh nhất trong toàn bộ đặc trưng bề mặt, hơn cả từ tục.

## 2. Từng emoji, đo thật

| Emoji | Số lần | Toxic |
|---|---|---|
| 😂 | 10 | 8 (80 %) |
| 😭 | 4 | **4 (100 %)** |
| 🥰 | 3 | **3 (100 %)** |
| 😞 | 1 | 1 |
| 🙃 | 1 | 1 |
| 😳 | 1 | 1 |
| 😁 | 1 | 1 |
| 🐰 | 1 | 1 |
| 🤣 | 2 | 1 (50 %) |
| 🗿 | 2 | 1 (50 %) |
| 💕 | 1 | **0** |
| 😅 | 1 | 0 |
| 👀 | 1 | 0 |
| 💁 | 1 | 0 |

Đáng chú ý: **🥰 và 😭 đều 100 % toxic**. Cả hai đều được dùng để mỉa — "🥰🥰🥰" sau câu chê, "😭" sau câu kháy. Đây chính là chỗ model thường đoán sai vì học "🥰 = tích cực".

## 3. Vì sao emoticon text mạnh hơn emoji Unicode

`=))` và `:))` là cách cười **bằng bàn phím**, xuất hiện nhiều ở người dùng lớn tuổi và trên bình luận gõ nhanh. Chúng không nằm trong bảng mã emoji nên mọi bộ lọc `emoji` tiêu chuẩn đều bỏ sót.

Ví dụ thật, toxic 100 %, không có emoji Unicode nào:

- "thanh minh làm gì vậy bạn =))))) ai lấy được bạn thì mình cũng nể người ta 10 phần"
- "Đúng kiểu k cùng tần số k thể nch vs nhau đc :)))))) nghe tứk vãi"
- "Ê cái câu Yết Kiêu mà ổng cũng sai đc luôn hả=))"
- "ông anh kia muốn đấm TG lắm r :))"
- "xưa me Hari dữ lắm mà đâu có với tới :)"

Năm câu trên đều qua mặt bộ lọc emoji.

## 4. Sửa pipeline — chỗ này là lỗi cũ

**Bản cũ ghi:** `text_norm` = NFC + lowercase + gộp khoảng trắng + chuẩn hoá teencode.

**Bản mới:**

    text_raw      nguyên văn, giữ 100 %
    text_model    NFC + lowercase + teencode map, GIỮ emoji và emoticon
    emoji_list    ["😂","🥰"]  — tách ra để làm feature
    emoji_count   số emoji Unicode
    emoticon_list ["=))",":))"] — tách riêng
    emoticon_count
    laugh_marker  1 nếu có 3 dấu ) trở lên liên tiếp

Tuyệt đối không có bước `remove_emoji`, `strip_emoji`, hay regex `[^\w\s]` nào trong code.

## 5. Đặc trưng emoji đưa vào model

Ngoài việc giữ emoji trong chuỗi cho tokenizer, thêm 5 đặc trưng số:

1. `has_laugh` — có `=))` hoặc `:))` hoặc 😂/🤣
2. `has_sad_cry` — có 😭/🥲 (trong ngữ cảnh drama thường là mỉa)
3. `has_love` — có 🥰/❤️/💕
4. `emoji_pos_ratio` — vị trí emoji / độ dài câu. Đặt cuối câu là mỉa, đặt giữa là nhấn.
5. `emoji_multiplicity` — số lần lặp. `:))))))` với 6 dấu ) khác `:))` với 2 dấu.

Với ViSoBERT, emoji được tokenizer tách thành byte-level, nên vẫn học được. Không cần map sang chữ.

## 6. Cảnh báo trung thực

Tương quan không phải nhân quả. Comment toxic có xu hướng dùng emoji cười **vì người viết đang cười để nói câu độc** — không phải vì emoji tạo ra toxic.

Và mẫu chỉ 119 dòng, riêng nhóm emoticon text có 17 dòng. Con số 88,2 % là **gợi ý mạnh, chưa phải kết luận**. Khi crawl đủ 50.514 comment phải đo lại, ghi cả khoảng tin cậy.

Nhưng kết luận thực hành thì rõ: **strip emoji là tự bịt mắt mình**. Đó là điều Operator đã chỉ ra đúng.

## 7. Việc phải làm

- [ ] Sửa `clean.py`: bỏ mọi bước xoá emoji.
- [ ] Thêm 5 đặc trưng emoji vào `comments.parquet`.
- [ ] Đo lại tỉ lệ toxic theo nhóm emoji trên toàn bộ tập crawl, kèm CI 95 %.
- [ ] Đưa `emoji_list` vào input model, không chỉ vào feature bảng.
