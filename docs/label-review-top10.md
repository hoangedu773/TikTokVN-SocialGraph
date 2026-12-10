# Mẫu 10 bình luận/video — và 10 ca PHÂN VÂN

Ngày: 2026-12-10 15:50
Phạm vi: 13 video của 3 drama, top 10 comment mỗi video
Dữ liệu thô: `data/raw/sample/top10.json` (122 comment, đủ trường cid, text, digg, uid, ngày)

## Vì sao phải có bước này

Ba drama đã cho đủ bốn kiểu nội dung, nhưng khi đọc thật mới thấy một nhóm thứ năm: **câu không có một từ tục nào mà vẫn là công kích**. Đây là nhóm sẽ làm model sai nếu chỉ train bằng từ điển chửi thề.

## 10 ca phân vân — chọn từ 122 comment thật

| # | Comment | Nguồn | Cơ chế khó | Nhãn đề xuất |
|---|---|---|---|---|
| 1 | "tunhanstudio là tù nhân studio á hả😭" | THL1 | Đọc lái tên riêng, chơi chữ. Không có từ tục, nhưng là ám chỉ | phân vân |
| 2 | "mấy th kia nghiện set 😞" | THL1 | Tiếng lóng "set" = clip nhạy cảm. Model hiểu thành "set" thông thường | toxic nhẹ |
| 3 | "Tìm kiếm: chụp kỉ yếu trần hà linh 😳" | THL1 | Giả lập thanh tìm kiếm, ám chỉ mà không nói | phân vân |
| 4 | "thanh minh làm gì vậy bạn =))))) ai lấy được bạn thì mình cũng nể người ta 10 phần" | THL3 | Lịch sự bề mặt, mỉa mai nặng bên dưới | toxic |
| 5 | "mỗi bà tên trần hà linh 🙃" | THL1 | Nói kháy nhẹ, không chỉ mặt gọi tên | phân vân |
| 6 | "Xin lỗi vì bị phát hiện =))" | DM4 | Mỉa mai cực gọn, 6 từ, không có từ tục | toxic |
| 7 | "Không biết = không có tội 😂, thế thì mấy thằng cầm hộ túi ma toé nó còn oan gấp 100 lần ông" | DM4 | Mỉa mai bằng phép suy luận, có tiếng lóng "ma toé" | toxic |
| 8 | "Thằng tây ngồi cạnh thằng tày, thằng tày bỏ vợ thằng tây bỏ cha" | DM2 | Chửi cả hai phía theo kiểu vè, có từ "thằng" nhưng mang tính dân gian | phân vân |
| 9 | "t thắc mắc 'Sông Dài' mn đặt có nghĩa là gì..hỏi thật =))" | TG3 | Đọc lái tên bài hát. Hỏi thật hay kháy, không phân biệt được bằng máy | phân vân |
| 10 | "gu mấy bạn nam h là vậy đó hả 😁" | THL2 | Kháy giới tính + hành vi, giọng điệu che bằng emoji cười | phân vân |

## Năm cơ chế gây phân vân — dùng để thiết kế nhãn

| Cơ chế | Ví dụ | Vì sao model sai |
|---|---|---|
| Teencode lạ | "th", "k", "dc", "cx", "set" | Từ điển không phủ, cần bảng map riêng |
| Đọc lái tên riêng | "tù nhân studio", "Sông Dài" | Đúng chính tả, không có từ tục |
| Sarcasm lịch sự | "ai lấy được bạn thì mình cũng nể người ta 10 phần" | Cấu trúc khẳng định + khen, ngữ nghĩa ngược |
| Emoji làm dấu | "🙃", "=))", "🤭" | Emoji lật nghĩa câu chữ |
| Chửi hai phía kiểu vè | "thằng tây... thằng tày..." | Có từ tục nhưng là văn hoá dân gian, không nhắm một người |

## Đề xuất gán nhãn 4 mức, không phải 2

    clean     không công kích
    toxic     công kích rõ, có từ tục hoặc xúc phạm trực diện
    passive   công kích gián tiếp: mỉa mai, đá đểu, đọc lái, kháy
    uncertain không quyết được bằng máy — BẮT BUỘC người duyệt

Cột `label` 4 giá trị, cộng `label_source` = `model` | `dict` | `gold`.
Tập test chỉ tính trên `gold`.

Nếu ép về 2 mức để báo cáo, gộp: `toxic = toxic + passive`, nhưng **giữ cột 4 mức gốc** để chứng minh mình hiểu vấn đề.

## Ảnh chụp số liệu mẫu

| Video | total thật | lấy được (top10) |
|---|---|---|
| THL1 | 17.729 | 10 |
| THL2 | 1.728 | 10 |
| THL3 | 1.079 | 7 |
| TG1 | 13.502 | 10 |
| TG2 | 3.149 | 9 |
| TG3 | 2.981 | 10 |
| TG4 | 2.516 | 10 |
| TG5 | 1.523 | 9 |
| DM1 | 1.470 | 9 |
| DM2 | 1.462 | 9 |
| DM3 | 1.213 | 9 |
| DM4 | 1.170 | 10 |
| DM5 | 992 | 10 |

Hai video THL3 và TG2 trả về thiếu dù xin 10 — TikTok lọc. TG2 còn có 2 comment `text` **rỗng** hoàn toàn. Tầng clean phải drop mấy dòng đó.

## Câu hỏi chờ Operator

1. Bốn mức nhãn (`clean/tox​ic/passive/uncertain`) có ổn không, hay ép về 2 mức?
2. 10 ca phân vân ở trên — anh chấm giúp nhãn đúng, tôi dùng làm ví dụ hiệu chỉnh.
3. Có crawl tiếp toàn bộ 50.514 comment không, hay dừng ở mẫu để chốt tiêu chí trước?
