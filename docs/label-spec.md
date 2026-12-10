# Spec nhãn: toxic nhị phân, bao gồm mỉa mai

Ngày: 2026-12-10 16:00
Quyết định của Operator: **cả 10 ca phân vân đều là toxic**. Không dùng mức `passive` riêng.

## 1. Hệ quả của quyết định này

Bỏ mức `passive`, chỉ còn **hai nhãn**:

    1 = toxic     công kích trực diện, mỉa mai, kháy, đọc lái, joke nhắm người
    0 = clean     không nhắm vào ai

Nhưng giữ **cột phụ mô tả cơ chế**, để lúc train còn biết vì sao model sai:

    mechanism: direct | sarcasm | pun | teencode | emoji | third_party

Nếu chỉ có nhãn 0/1 mà không có cột cơ chế, lúc model sai sẽ không biết sửa gì.

## 2. Đã chấm toàn bộ 122 comment mẫu

File: `data/clean/seed-labels.json`

| Chỉ số | Giá trị |
|---|---|
| Comment giữ lại | **119** (3 bị drop: 1 rỗng + 2 rỗng khác) |
| Toxic (nhãn 1) | **61** |
| Clean (nhãn 0) | **58** |
| Tỉ lệ toxic | **51,3 %** |

Tỉ lệ 51/49 là gần hoàn hảo cho classification. Không cần oversample ở mức tổng.

Nhưng phân bố **theo video** rất lệch:

| Video | Toxic | Clean | Ghi chú |
|---|---|---|---|
| DM5 (thừa nhận chất cấm) | 10 | 0 | 100 % toxic |
| DM4 (lên tiếng shisha) | 8 | 2 | 80 % |
| THL1 (chính chủ 30,8M) | 7 | 3 | 70 % |
| TG2 (Nhã Phương) | 6 | 1 | 86 % |
| TG5 (tổng hợp P16) | 6 | 3 | 67 % |
| DM3 (vứt thuốc lá điện tử) | 5 | 4 | 56 % |
| THL2 (vbiznews) | 5 | 5 | 50 % |
| DM2 (vứt pod bị quay) | 3 | 6 | 33 % |
| TG1 (showbizinsider 9,2M) | 3 | 6 | 33 % |
| THL3 (thanh minh) | 3 | 4 | 43 % |
| TG3 (vở kịch buồn) | 3 | 7 | 30 % |
| TG4 (ánh mắt vỡ oà) | 2 | 8 | 20 % |
| **DM1 (mất kênh)** | **0** | **9** | **0 %** |

**Phát hiện quan trọng:** mật độ toxic phụ thuộc **chủ đề video**, không phụ thuộc drama. Video về hacker (DM1) sạch hoàn toàn. Video về thừa nhận sai phạm (DM5) toxic 100 %.

Hệ quả: nếu crawl ngẫu nhiên, tập sẽ không có nhóm khó. Phải **crawl theo video đã biết toxic cao** — đúng như danh sách đã duyệt.

## 3. Model phải nhạy ở đâu

| Cơ chế | Ví dụ thật | Model thường sai vì |
|---|---|---|
| Teencode | "mấy th kia nghiện set 😞" · "nch vs nhau" | Token "set", "nch" thành UNK |
| Đọc lái | "tunhanstudio là tù nhân studio" · "'Sông Dài' đặt có nghĩa là gì" | Đúng chính tả, không trùng từ điển |
| Sarcasm lịch sự | "ai lấy được bạn thì mình cũng nể người ta 10 phần" | Có từ "nể" → model đoán tích cực |
| Emoji lật nghĩa | "🙃" "=))" "🤭" sau câu khen | Bỏ emoji là mất nghĩa |
| Mỉa bằng suy luận | "Không biết = không có tội 😂, thế thì mấy thằng cầm hộ túi ma toé..." | Câu dài, chủ ngữ bị đảo |
| Joke ngầm | "Mình để tạm cái bộ pc ở đây" | Không có từ tục, là đe doạ ngầm |

## 4. Kiến trúc đề xuất để đạt độ nhạy đó

**Bước 1 — Base model.** `uitnlp/visobert` hoặc `vinai/phobert-base-v2`. ViSoBERT mạnh hơn trên teencode mạng xã hội. Chạy được trên T4 với `batch=32`, `max_len=128`.

**Bước 2 — Thêm ngữ cảnh.** Không đưa comment trần. Ghép:

    [CAPTION VIDEO] + [SEP] + [TÊN NHÂN VẬT CHÍNH] + [SEP] + [COMMENT]

Vì "Diễn giỏi thật" là khen nếu không biết video nói gì, là mỉa nếu biết video là drama.

**Bước 3 — Dữ liệu ngoài.** Fine-tune trên ViHSD (33.400) + ViCTSD trước, rồi mới học seed set của mình. Nếu chỉ có 1.000 dòng thì model sẽ học vẹt.

**Bước 4 — Hard example mining.** Nhân bản các ca `mechanism in (sarcasm, pun, emoji)` **×5** trong tập train. Chỉ nhân bản tập train, không đụng val/test.

**Bước 5 — Loss.** Focal loss `gamma=2` thay cho cross-entropy. Ca khó là ca model đã sai, focal giữ trọng số cho chúng.

**Bước 6 — Mở rộng nhãn.** Dùng LLM làm labeler cho 50.514 comment, xuất `weak_label` + `weak_score`, sau đó người duyệt một mẫu để đo đồng thuận.

## 5. Ngân sách nhãn người

| Tập | Số dòng | Mục đích |
|---|---|---|
| Seed (đã có) | 119 | ví dụ và smoke test |
| Train gold | 700 | học |
| Val gold | 100 | chọn epoch |
| Test gold | 200 | báo cáo số cuối |

Tổng **1.000 dòng gán tay**. Trong đó **bắt buộc ít nhất 300 dòng thuộc nhóm mỉa mai/đọc lái/emoji** — nếu không, model lại đạt 99 % accuracy bằng cách đoán "clean".

## 6. Tiêu chí nghiệm thu cho phần model

- [ ] Test set 200 dòng gold, không dòng nào trùng train.
- [ ] Báo cáo **macro-F1**, không phải accuracy. Accuracy vô nghĩa khi lệch nhóm.
- [ ] Báo cáo riêng F1 cho nhóm `mechanism = sarcasm` — đây là con số thật chứng minh model "nhạy".
- [ ] Confusion matrix kèm 10 ví dụ sai nhiều nhất.
- [ ] Không tuyên bố "hiểu tiếng Việt" nếu F1 nhóm sarcasm dưới 0,7.

## 7. Câu hỏi chờ Operator

1. Seed 119 dòng đã chấm — anh duyệt được chưa, hay muốn sửa ca nào?
2. Ai gán 1.000 dòng gold: anh tự gán, hay tôi gán rồi anh review?
3. Có cần báo cáo F1 riêng cho nhóm mỉa mai không, hay chỉ F1 tổng?
