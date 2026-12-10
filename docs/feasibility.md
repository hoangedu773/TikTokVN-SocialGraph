# Đánh giá khả thi: crawl TikTok bằng DSH browser để tái tạo schema ego-Facebook

Ngày: 2026-12-10 / Trạng thái: đã kiểm chứng live, chờ Operator chốt
Môi trường đo: dsh_browser, chưa đăng nhập TikTok, IP văn phòng

## 1. Kết quả đo thật (không suy đoán)

| Bề mặt | Kết quả | Bằng chứng |
|---|---|---|
| Mở trang profile `/@tiktok` | OK, không captcha | state: 79 button, 86 link, text có "97.7M Follower" |
| JSON nhúng `__UNIVERSAL_DATA_FOR_REHYDRATION__` | Có, parse được | trả `user.id=107955`, `secUid=MS4wLjABAAAAv7iSuuX...`, `privateAccount=false` |
| Stats node từ JSON nhúng | 6 chiều ngay | `followerCount=97700000`, `followingCount=2`, `heartCount=471900000`, `videoCount=1525`, `diggCount=0`, `friendCount=2` |
| Endpoint `/api/user/list/` (follower + following) | **CHẶN** | HTTP 400, `statusCode 10201 err input` — thiếu chữ ký X-Bogus/MS_TOKEN |
| Endpoint `/api/post/item_list/` | **RỖNG** | HTTP 200, body 0 byte |
| Endpoint `/api/search/general/full/` | **OK** | HTTP 200, 113.672 byte, `status_code 0`, 10 item |
| Endpoint `/api/comment/list/` | **OK, phân trang được** | 4 request liên tiếp: 20/20/20/9 comment, `total=138`, `has_more` giảm đúng, 4,8 giây, không bị chặn |
| Endpoint `/api/challenge/detail/` | OK | `fyp` → `videoCount`, `viewCount=133345500000000` |
| oEmbed | OK | 684 byte metadata |

### Những gì search trả về cho mỗi video

`id, desc, createTime, author{id, uniqueId, nickname, signature, verified, secUid, privateAccount}, authorStats{followingCount, followerCount, heartCount, videoCount, diggCount, friendCount}, stats{diggCount, shareCount, commentCount, playCount, collectCount}, challenges[], music{id, title, author}`

Đây là **entity + 11 chiều số** trên một dòng, không cần login.

### Những gì comment trả về

`cid, text, aweme_id, create_time, digg_count, user{uid, nickname, avatar, unique_id}`

## 2. Kết luận thẳng

**Khả thi — nhưng không phải "ego-Facebook của TikTok".** Ba phần tách rõ:

| Thành phần SNAP | Tái tạo được? | Cách |
|---|---|---|
| `*.feat` (vector node) | **CÓ, dư** | 11 chiều từ authorStats + stats, chưa cần suy diễn |
| `*.edges` (quan hệ bạn bè) | **KHÔNG**, nếu không login | `user/list` cần chữ ký. Không tự sinh được |
| `*.circles` (nhãn nhóm) | **KHÔNG có ground truth** | Phải tự sinh bằng Louvain trên graph thay thế |

**Điểm chết thật sự:** SNAP ego-Facebook có circles do con người gán. TikTok không cho ta thứ đó. Mọi "circle" ta tạo ra đều là nhãn máy — vẫn dùng được để train, nhưng báo cáo phải ghi rõ.

## 3. Ba phương án

**A. Co-engagement graph (khuyến nghị).**
Lấy N video qua `search/general/full` → mỗi video lấy comment qua `comment/list` → dựng graph 3 lớp: `user –comment–> video –authored_by–> author`. Chiếu xuống user–user khi cùng bình luận một video, cùng hashtag, cùng sound.
- Giả định: quan hệ tương tác là proxy đủ tốt cho "quan hệ xã hội".
- Gãy đầu tiên khi: giảng viên hỏi "đây có phải quan hệ bạn bè không" — câu trả lời là không.
- Chi phí: 1 script, chạy được ngay hôm nay.

**B. Login bằng tài khoản thật rồi bấm UI lấy follower/following.**
- Giả định: UI vẫn cho xem list sau khi login (cần test — chưa có account).
- Gãy đầu tiên khi: TikTok chặn ở 50–100 mục, hoặc khóa tài khoản vì hành vi bất thường.
- Chi phí: phải có account, phải chạy chậm, không tái lập được.

**C. Kết hợp: A làm cạnh, B làm xác thực.**
Dùng A xây graph lớn, dùng B lấy một ego-net nhỏ thật (1 tài khoản, 2-hop) để **đo độ chính xác** của graph A. Đây là cách hội đồng hay hỏi: "sao em biết graph của em đúng?".
- Chi phí: gấp đôi công, nhưng có số liệu bảo vệ.

**Khuyến nghị: A trước, C nếu còn thời gian.** B một mình không chạy được vì phụ thuộc account.

**Better approaches:** dùng lại Lớp 2 trong spec cũ (Twitch Gamers / LastFM) cho phần **có nhãn thật**, và TikTok chỉ làm phần **minh hoạ pipeline crawl**. Rẻ hơn nhiều, và không rủi ro khi bảo vệ.

## 4. Vấn đề lớn nhất: nhãn vi phạm

Comment TikTok **không có nhãn**. Ba cách, độ tin giảm dần:

1. Gán bằng model có sẵn (viBERT toxic, ViHSD checkpoint) → nhãn yếu, nhưng ghi được "weak supervision".
2. Heuristic: từ điển chửi thề tiếng Việt + `digg_count` cao làm trọng số.
3. Người gán tay 500–1000 mẫu → nhãn vàng cho test set, đây là thứ nên làm.

Không có nhãn người thì phần phát hiện bình luận vi phạm **không có test set thật**. Đây là chỗ tôi khuyên Operator đầu tư thời gian nhất.

## 5. Rủi ro kỹ thuật

| Rủi ro | Mức | Xử lý |
|---|---|---|
| Endpoint đổi / thêm chữ ký | Cao — đã thấy 10201 | Thiết kế chạy qua browser page context, không gọi HTTP trực tiếp; lưu raw JSON trước khi parse |
| Rate limit khi quét rộng | Trung bình — 4 request/4,8s chưa sao | Nghỉ ngẫu nhiên 0,8–2s, giới hạn 1 request/2s, backoff 429 |
| Nội dung không ổn định (video bị xoá) | Cao | Lưu raw snapshot, không re-fetch |
| ToS TikTok cấm thu thập tự động quy mô lớn | Có thật | Giữ quy mô nhỏ (≤ 5.000 video), chỉ dùng cho nghiên cứu, không phát hành lại dữ liệu thô |

## 6. Tiêu chí nghiệm thu

- [ ] `crawl.py` chạy 500 video, ra `raw/*.json` không lỗi giữa đường.
- [ ] `build_graph.py` ra `nodes.parquet`, `edges.parquet`, `comments.parquet` cùng schema mục 3 của spec cũ.
- [ ] Node có >= 6 chiều số thực (đã chứng minh: 11).
- [ ] `stats.json`: số node, cạnh, comment, tỉ lệ user có >= 2 tương tác.
- [ ] Báo cáo ghi rõ: edge là co-engagement, circle là Louvain, nhãn toxic là weak label.

## 7. Câu hỏi chốt

1. Chấp nhận edge = co-engagement, hay bắt buộc phải là quan hệ follow thật?
2. Có tài khoản TikTok sẵn sàng dùng cho phương án B không?
3. Nhãn toxic: tự gán tay 500 mẫu, hay dùng model có sẵn rồi chỉ đo trên tập nhỏ?
