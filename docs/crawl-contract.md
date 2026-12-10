# Crawl contract — hợp đồng thi hành

Ngày: 2026-12-10 16:20
Trạng thái: **sẵn sàng code**, không cần hỏi thêm

## 0. Đủ hay chưa — tự đánh giá

| Hạng mục spec | Có? | Ghi chú |
|---|---|---|
| Danh sách video + ID | ✓ | 13 video, `drama-shortlist.md` |
| Endpoint + tham số | ✓ | `/api/comment/list/`, `count=20` |
| Rate limit | ✓ | 1,1 giây/request |
| Schema output | ✓ | mục 3 dưới, đã sửa cho nhãn nhị phân + emoji |
| Resume khi đứt | ✗ → đã bù | mục 4 |
| Retry / backoff | ✗ → đã bù | mục 5 |
| Kiểm tra sau crawl | ✗ → đã bù | mục 7 |
| Phân bổ request | ✗ → đã bù | mục 2 |

Ba mục cuối trước đây chỉ nói định tính. Dưới đây là số cụ thể.

## 1. Danh sách video — chốt cứng

    THL1  7504139810169212178   total 17729
    THL2  7471118771936070920   total 1728
    THL3  7476705483290692882   total 1079
    TG1   7684719587337719058   total 13502
    TG2   7699417221424073985   total 3149
    TG3   7693042070973353217   total 2981
    TG4   7700099988080119047   total 2516
    TG5   7688593413242932498   total 1523
    DM1   7355706755701165330   total 1470
    DM2   7546193806241189138   total 1462
    DM3   7454922651987954952   total 1213
    DM4   7546292051952930056   total 1170
    DM5   7546280617172880658   total 992

## 2. Phân bổ request — tính theo `total`

Mỗi request lấy tối đa 20 comment. Số request = `ceil(total / 20)`.

| Video | Request | Thời gian @1,1 s |
|---|---|---|
| THL1 | 887 | 16,3 phút |
| TG1 | 676 | 12,4 phút |
| TG2 | 158 | 2,9 phút |
| TG3 | 150 | 2,8 phút |
| TG4 | 126 | 2,3 phút |
| THL2 | 87 | 1,6 phút |
| TG5 | 77 | 1,4 phút |
| THL3 | 54 | 1,0 phút |
| DM1 | 74 | 1,4 phút |
| DM2 | 74 | 1,4 phút |
| DM3 | 61 | 1,1 phút |
| DM4 | 59 | 1,1 phút |
| DM5 | 50 | 0,9 phút |
| **Tổng** | **2.533** | **≈ 46,4 phút** |

Thực tế sẽ ít hơn vì TikTok trả ít hơn `total` — trang cuối thường rỗng sớm. Kế hoạch dừng khi `has_more == 0` hoặc khi trang trả về 0 comment, không chạy đủ 887 request nếu không cần.

## 3. Schema output — bản cuối

`data/raw/comments/<aweme_id>/page-<NNN>.json` — nguyên văn response, không sửa.

`data/clean/comments.parquet`:

    cid:int64
    aweme_id:int64
    user_id:int64
    unique_id:string
    text_raw:string            # nguyên văn 100%
    text_model:string          # NFC+lowercase+teencode, GIỮ emoji
    emoji_list:list<string>
    emoticon_list:list<string>
    laugh_marker:uint8
    create_time:int64
    digg_count:int32
    reply_count:int32
    lang:string
    video_label:string         # THL1..DM5
    label:uint8|null           # 1 toxic / 0 clean / null chưa gán
    label_source:string        # gold | model | null

File riêng `data/clean/seed-labels.json` — 119 dòng đã gán tay.

## 4. Resume — chống mất khi đứt

Mỗi video có `data/raw/comments/<aweme_id>/state.json`:

    {"aweme_id":"...", "cursor": 320, "fetched": 340, "has_more": 1,
     "requests": 16, "last_ts": 1789000000}

Luật:
1. Khởi động: nếu `state.json` tồn tại và `has_more==1`, đọc `cursor` và tiếp tục.
2. Mỗi trang xong: ghi file page, sau đó ghi `state.json` **ngay**. Không gộp.
3. Xong video: đặt `has_more=0`, không crawl lại trừ khi xoá state.
4. Không bao giờ ghi đè `page-NNN.json` đã tồn tại.

## 5. Retry và dừng

| Tình huống | Hành động |
|---|---|
| HTTP 200, `status_code != 0` | Ghi log, dừng video đó, sang video kế |
| HTTP 429 | Nghỉ 20 s, thử lại; lần 2 nghỉ 60 s; lần 3 bỏ video |
| HTTP 5xx | Nghỉ 5 s, thử lại tối đa 3 lần |
| `fetch` throw | Nghỉ 3 s, thử lại tối đa 2 lần |
| Trang trả 0 comment 3 lần liên tiếp | Dừng video, đánh dấu `exhausted` |
| 10 video lỗi liên tiếp | Dừng toàn bộ, ghi `abort.json` |

## 6. Chạy ở đâu

Script chạy **trong page context** qua `dsh_browser_execute`. Giới hạn cứng của một lần gọi là **20 giây**.

Vì vậy chia việc: mỗi lần gọi xử lý **một khối 6–8 request**, trả JSON trạng thái về, rồi gọi lần tiếp. Không viết vòng lặp 887 request trong một lần gọi — sẽ timeout.

Thứ tự: DM5 → DM4 → DM3 → DM2 → DM1 → THL3 → THL2 → THL1 → TG5 → TG4 → TG3 → TG2 → TG1.
Video nhỏ trước để phát hiện lỗi sớm, video lớn sau.

## 7. Kiểm tra sau crawl — bắt buộc chạy

    for each video:
      assert fetched >= 0.5 * total          # lấy được ít nhất 50% total
      assert 0 <= fetched-comment-rows <= fetched  # không mất dòng
      assert duplicate_cid_count == 0        # không trùng
      assert empty_text_ratio < 0.05         # dưới 5% rỗng

Sinh `data/clean/crawl-report.json`:

    {"video":"THL1","total":17729,"fetched":...,"requests":...,
     "empty_text":...,"duplicates":0,"status":"ok|partial|failed",
     "started_at":...,"finished_at":...}

Nếu video nào `fetched < 0.5 * total` → đánh dấu `partial`, ghi vào báo cáo, không giả vờ đủ.

## 8. Checklist trước khi bấm chạy

- [ ] Browser đang đăng nhập, `msToken` còn hạn
- [ ] `data/raw/comments/` tồn tại và ghi được
- [ ] Gọi thử 1 request vào THL3, kiểm `status_code==0`
- [ ] Disk còn >= 500 MB

## 9. Ước lượng dung lượng

Mỗi trang ~40 KB (20 comment đầy đủ). 2.533 trang → **~100 MB** raw. Parquet sau làm sạch khoảng **8 MB**.

Fit thoải mái trong Colab lẫn ổ local.

## 10. Việc chưa chốt — không chặn crawl

| Câu hỏi | Mặc định nếu không trả lời |
|---|---|
| Có crawl reply không? | **Không.** Chỉ comment gốc |
| Chặn trần bao nhiêu comment/video? | **Không chặn**, chạy tới `has_more==0` |
| Ai gán 1.000 dòng gold? | **Để sau**, crawl không cần nhãn |


---

## 11. CẬP NHẬT: crawl reply — số đo thật và trần bắt buộc

Operator chốt **có crawl reply**. Đã kiểm chứng endpoint:

    GET /api/comment/list/reply/?aid=1988&comment_id=<cid>&count=20&cursor=0&item_id=<aweme_id>

**Thiếu `item_id` → `status_code: 5`, body 91 byte.** Có `item_id` → `status_code: 0`, 20 reply, 70 KB. Đây là tham số bắt buộc, dễ mất nhất khi viết lại script.

### Mật độ reply đo trên trang đầu mỗi video

| Video | total comment | reply/comment (mẫu 20) | Ước tổng reply |
|---|---|---|---|
| TG1 | 13.502 | **160,8** | ≈ 2.171.000 |
| THL1 | 17.729 | **107,3** | ≈ 1.902.000 |
| TG4 | 2.516 | 33,1 | ≈ 83.000 |
| DM1 | 1.470 | 22,4 | ≈ 33.000 |
| DM4 | 1.170 | 15,2 | ≈ 17.800 |
| THL3 | 1.079 | 14,6 | ≈ 15.800 |
| DM5 | 992 | 12,0 | ≈ 11.900 |
| THL2 | 1.728 | 9,3 | ≈ 16.100 |
| DM3 | 1.213 | 9,0 | ≈ 10.900 |

### Kết luận cứng

Crawl **toàn bộ** reply: ~4,3 triệu reply ÷ 20 = **≈ 215.000 request** × 1,1 s = **≈ 66 giờ**.

Không khả thi. Phải đặt trần.

### Ba mức trần — chọn một

| Mức | Luật | Request thêm | Tổng thời gian |
|---|---|---|---|
| **R1 (đề xuất)** | 1 trang 20 reply cho mỗi comment gốc có `reply_total > 0` | ≈ 2.533 | **≈ 93 phút** |
| R2 | 1 trang reply chỉ cho comment gốc `digg >= 10` | ≈ 900 | ≈ 63 phút |
| R3 | 2 trang (40 reply) cho comment gốc `digg >= 50` | ≈ 400 | ≈ 53 phút |

Đề xuất **R1**: phủ mọi comment có tranh luận, không bỏ sót nhánh nào, vẫn dưới 2 giờ.

### Schema bổ sung

`comments.parquet` thêm:

    parent_cid:int64|null     # null nếu là comment gốc
    is_reply:uint8

Reply lưu cùng bảng, phân biệt bằng `is_reply`. Mọi cột nhãn giữ nguyên.

### Trạng thái chạy

DM5 đã chạy 10 trang = 197 comment, `cursor=200`, `has_more=1`, lưu tại
`data/raw/comments/7546280617172880658/page-000.json`.
