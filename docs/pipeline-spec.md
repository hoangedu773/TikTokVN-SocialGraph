# SPEC — Pipeline gom & xử lý dữ liệu TikTok thành bộ dạng SNAP ego-Facebook

Ngày: 2026-12-10 / Trạng thái: chờ Operator login, sẵn sàng chạy
Tiền đề: đã kiểm chứng `search/general/full` và `comment/list` trả JSON khi chưa login (xem feasibility.md cùng ngày)

---

## 1. Từ khoá seed — lấy từ TikTok search thật, không bịa

Gom bằng cách query `/api/search/general/full` và đọc trường `challenges[]`, `desc`. Các cụm có mặt thật trong kết quả:

**Nhóm phốt / drama**
`bóc phốt`, `bocphot`, `phốt`, `drama`, `drama viral`, `sự thật`, `suthat`, `nói xấu`, `bằng chứng`

**Nhóm tiền / từ thiện**
`sao kê`, `saoke`, `sao kê tài khoản`, `từ thiện`, `tuthien`, `quỹ trăng khuyết`, `từ thiện trăng khuyết`, `com 0 đồng`, `minh bạch`

**Nhóm showbiz**
`showbiz`, `tintucshowbiz`, `drama showbiz`, `trấn thành`, `nguyễn phương hằng`, `kenh14`, `thegioishowbiz`

**Nhóm đời thường dễ sinh chửi**
`review quán`, `miale`, `danthy`, `body shaming`, `giang hồ mạng`

Nguyên tắc: mỗi từ khoá chạy tối đa **3 trang** (`count=20`), lưu cả khi ít kết quả. Không cố định danh sách — ghi lại tag nào trả nhiều comment nhất rồi mở rộng.

## 2. Tầng 1 — Crawl thô

```
data/raw/
  search/<keyword-slug>/page-00.json      # nguyên văn response search
  comments/<aweme_id>/page-00.json        # nguyên văn response comment
  profile/<uniqueId>.json                 # nguyên văn __UNIVERSAL_DATA_FOR_REHYDRATION__
  crawl_manifest.jsonl                    # 1 dòng / 1 request: url, ts, status, bytes, sha256
```

Luật chạy:
- Mọi request đi qua **page context** bằng `dsh_browser_execute` + `fetch(credentials:'include')`, không gọi HTTP ngoài. Lý do: cần cookie + same-origin, và đã thấy gọi ngoài bị 10201.
- Giãn cách 1,2 giây/request, nghỉ 5 giây mỗi 25 request. Gặp 429 → backoff gấp đôi, tối đa 3 lần.
- Lưu **raw trước**, parse sau. Raw là bằng chứng, không ghi đè.
- Không crawl lại URL đã có trong manifest với cùng sha256.

## 3. Tầng 2 — Làm sạch

`clean.py` chạy trên raw, ra `data/clean/`:

| Bảng | Trường | Luật sạch |
|---|---|---|
| `videos.parquet` | `video_id, desc, create_time, author_id, play_count, comment_count, digg_count, share_count, collect_count` | dedup theo `video_id`, giữ bản mới nhất |
| `authors.parquet` | `author_id, unique_id, sec_uid, nickname, signature, verified, private_account, follower_count, following_count, heart_count, video_count, digg_count, friend_count` | dedup theo `author_id` |
| `comments.parquet` | `cid, aweme_id, text, create_time, digg_count, reply_count, user_id, user_nickname, unique_id` | drop `text` rỗng hoặc chỉ có emoji |
| `video_hashtag.parquet` | `video_id, hashtag` | lowercase, bỏ dấu cách |
| `video_music.parquet` | `video_id, music_id, music_title, music_author` | — |

Chuẩn hoá text cho `comments.text`:
1. Giữ nguyên bản gốc ở cột `text_raw`.
2. `text_norm`: Unicode NFC, lowercase, gộp khoảng trắng, chuẩn hoá teencode phổ biến (`ko`→`không`, `k`→`không`, `dc`→`được`, `j`→`gì`, `z`→`vậy`).
3. Cột `lang` bằng heuristic: có ký tự Việt → `vi`, ngược lại `unknown`.

## 4. Tầng 3 — Ép về schema SNAP

Đây là phần trả lời "spec chuẩn như ego-Facebook".

| SNAP | Bản TikTok | Cách sinh |
|---|---|---|
| `*.feat` | `nodes.features` | 11 chiều số từ `authors` (log1p chuẩn hoá): `follower, following, heart, video, digg, friend` + one-hot `verified`, `private` + `log(1+total_comment_received)`, `log(1+avg_digg_per_comment)`, `distinct_hashtag_count` |
| `*.edges` | `edges.parquet` | `src, dst, weight, kind`. Ba loại cạnh: `co_comment` (2 user cùng bình luận 1 video), `co_hashtag` (2 author cùng hashtag), `mention` (nếu text có @) |
| `*.circles` | `circles.parquet` | Louvain trên `edges` (weighted), giữ community >= 5 node, đặt tên `c-<số thứ tự>` |
| `*.egofeat` | — | Bỏ. Không có khái niệm ego node |
| `*.featnames` | `feature_names.json` | Danh sách 11 tên chiều, ghi thật chứ không ẩn danh |

Luật cạnh:
- `co_comment`: cần **>= 2 video chung** giữa 2 user mới tạo cạnh. Nếu chỉ 1 video thì nhiễu.
- Trọng số `weight = số video chung`, chuẩn hoá `log1p`.
- Cạnh undirected → `src < dst`, dedup.

## 5. Tầng 4 — Cặp train (link prediction)

Từ `edges` sinh `pairs.parquet`:
- Dương: cạnh thật, `label=1`.
- Âm: lấy mẫu 2-hop, cùng bucket bậc ±20%, `label=0`, tỉ lệ **1:3**.
- 14 feature như spec ego-Facebook cũ, thay `cosine_profile_sim` bằng cosine trên 11 chiều node.
- Split **theo community** (không theo cặp) để tránh rò rỉ: 70/15/15.

## 6. Nhãn vi phạm

Comment TikTok không có nhãn. Ba lớp:

1. `label_model`: chạy model toxic tiếng Việt có sẵn → cột `weak_label`, `weak_score`.
2. `label_dict`: danh sách teencode chửi thề tiếng Việt → cột `lex_hit`.
3. `label_gold`: Operator gán tay 500–1000 dòng → cột `gold_label`, chỉ có ở tập con.

Test set **chỉ** dùng `label_gold`. Báo cáo ghi rõ phần còn lại là weak supervision.

## 7. Tiêu chí nghiệm thu

- [ ] `crawl_manifest.jsonl` >= 500 dòng, không dòng nào status != 200.
- [ ] `authors.parquet` >= 300 dòng, mỗi dòng đủ 11 cột feature.
- [ ] `comments.parquet` >= 20.000 dòng sau làm sạch.
- [ ] `edges.parquet` >= 5.000 cạnh `co_comment`.
- [ ] `circles.parquet` >= 10 community.
- [ ] `stats.json` có: số node, cạnh, cặp, tỉ lệ nhãn, phân bố độ dài comment.
- [ ] Pipeline chạy lại từ raw không cần mạng.

## 8. Rủi ro

| Rủi ro | Xử lý |
|---|---|
| Login xong endpoint đổi hành vi | Test lại 3 endpoint ngay sau login, ghi kết quả vào manifest |
| `publish_time` không lọc được (đã thử: vẫn trả 2023) | Lọc theo `create_time` ở tầng clean, không tin tham số |
| Video bị xoá giữa lúc crawl | Bỏ qua, giữ raw cũ |
| Comment bị TikTok lọc bớt (thấy 138 total nhưng trang 4 chỉ 9) | Ghi nhận `total` vs `fetched` trong stats |
| Dữ liệu chứa thông tin cá nhân | Chỉ lưu `user_id` dạng số, **không** lưu avatar URL, không lưu số điện thoại trong text |
