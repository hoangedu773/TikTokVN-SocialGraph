# SPEC — Bộ dữ liệu TikTok dạng SNAP ego-Facebook

Phiên bản: 1.0 (draft chờ duyệt)
Ngày: 2026-12-10
Tên bộ dữ liệu: `TikTokVN-SocialGraph`
Định dạng chuẩn tham chiếu: SNAP `ego-Facebook` (readme-Ego.txt)

---

## 0. Hợp đồng brainstorm

**Outcome**
Một bộ dữ liệu đóng gói được, cùng hình dạng với SNAP ego-Facebook: có node feature vector, có cạnh, có nhãn nhóm, có comment kèm nhãn vi phạm — kèm README mô tả từng file đúng chuẩn SNAP.

**Constraints**
- Crawl qua browser page context, không gọi HTTP ngoài (endpoint trả `10201` khi thiếu cookie).
- Không lưu PII: chỉ `user_id` số, không avatar URL, không số điện thoại.
- Chạy lại được offline từ `data/raw/`.
- Toàn bộ nằm vừa ổ Colab (disk ~78 GB).

**Non-goals**
- Không crawl toàn bộ TikTok. Giới hạn 500–2.000 video.
- Không xây model production. Chỉ dataset + baseline.
- Không lấy quan hệ follow thật (endpoint `user/list` bị chặn, xem mục 6).

**Acceptance criteria**
- [ ] `README.md` của bộ dữ liệu có đủ 6 mục như SNAP: information, statistics, files, schema, source, usage.
- [ ] `stats.json` khớp số thật sau khi crawl, không hard-code.
- [ ] 5 bảng Parquet mở được bằng `pd.read_parquet`, schema đúng mục 3.
- [ ] `pairs.parquet` có >= 12 feature/edge và split theo community.
- [ ] `comments.parquet` có cột `weak_label` + `gold_label` (subset).

**Trade-offs** (đã so sánh ở `feasibility.md`)

| Phương án | Giả định lớn nhất | Gãy đầu tiên khi |
|---|---|---|
| A. Co-engagement graph | Tương tác là proxy đủ tốt cho quan hệ xã hội | Hội đồng hỏi "đây có phải quan hệ bạn bè" |
| B. Login lấy follower list | UI vẫn cho xem list sau login | TikTok chặn ở 50–100 mục hoặc khoá tài khoản |
| C. A + B xác thực chéo | Lấy được 1 ego-net nhỏ thật | Không có account |

**Better approaches:** dùng Twitch Gamers / LastFM cho phần **có nhãn ground truth**, TikTok chỉ để minh hoạ pipeline crawl. Rẻ hơn, không rủi ro phản biện. Vẫn nằm trong scope nếu Operator muốn.

---

## 1. Dataset information

Bộ dữ liệu thu thập từ TikTok Việt Nam qua các từ khoá drama/phốt/sao kê. Gồm 4 lớp thực thể: **author** (người đăng), **video**, **comment**, **hashtag/music**.

Khác SNAP ở ba điểm, phải ghi rõ trong README:
1. SNAP có **ego node** trung tâm. Bộ này không có — graph là phẳng.
2. SNAP có **circles do người gán**. Bộ này circles do Louvain sinh.
3. SNAP edge là quan hệ bạn bè. Bộ này edge là **co-engagement** (cùng bình luận / cùng hashtag).

Ba điểm này là **khai báo trung thực**, không phải lỗi. Đưa vào README ngay từ dòng đầu.

## 2. Dataset statistics

Điền sau khi crawl bằng `stats.json`. Khung bảng:

| Chỉ số | Giá trị |
|---|---|
| Videos | (chờ crawl) |
| Authors | (chờ crawl) |
| Comments | (chờ crawl) |
| Edges `co_comment` | (chờ crawl) |
| Edges `co_hashtag` | (chờ crawl) |
| Circles (community) | (chờ crawl) |
| Pairs train/val/test | (chờ crawl) |
| Tỉ lệ comment có `gold_label` | (chờ gán tay) |

## 3. Files

| File | Mô tả | Định dạng |
|---|---|---|
| `nodes.parquet` | Một dòng một author, kèm vector feature | Parquet, 1 dòng/author |
| `node_features.parquet` | Vector 11 chiều, tách riêng | Parquet, cột `feature_0..feature_10` |
| `feature_names.json` | Tên 11 chiều, **ghi thật** không ẩn danh | JSON array |
| `edges.parquet` | Cạnh giữa các author | `src,dst,weight,kind` |
| `circles.parquet` | Nhóm do Louvain sinh | `community_id,node_id` |
| `videos.parquet` | Video kèm stats | xem mục 4 |
| `comments.parquet` | Bình luận kèm nhãn | xem mục 4 |
| `video_hashtag.parquet` | Video ↔ hashtag | `video_id,hashtag` |
| `pairs.parquet` | Cặp train link prediction | xem mục 5 |
| `stats.json` | Toàn bộ số đếm | JSON |
| `README.md` | Mô tả bộ dữ liệu | Markdown |

## 4. Schema chi tiết (chuẩn hoá kiểu SNAP)

**nodes.parquet**

    node_id:int64          # remap 0..N-1
    author_id:int64        # id gốc TikTok
    unique_id:string
    nickname:string
    verified:bool
    private_account:bool
    follower_count:int64
    following_count:int32
    heart_count:int64
    video_count:int32
    digg_count:int32
    friend_count:int32
    total_comments_received:int64
    avg_digg_per_comment:float32
    distinct_hashtag_count:int32

**nodes.features — 11 chiều, đúng thứ tự `feature_0..feature_10`**

    feature_0  log1p(follower_count)
    feature_1  log1p(following_count)
    feature_2  log1p(heart_count)
    feature_3  log1p(video_count)
    feature_4  log1p(digg_count)
    feature_5  log1p(friend_count)
    feature_6  verified (0/1)
    feature_7  private_account (0/1)
    feature_8  log1p(total_comments_received)
    feature_9  log1p(avg_digg_per_comment)
    feature_10 log1p(distinct_hashtag_count)

Chuẩn hoá z-score **sau** khi log, lưu `mean`/`std` trong `stats.json` để tái lập.

**edges.parquet**

    src:int64, dst:int64, weight:float32, kind:uint8
    # src < dst luôn đúng; kind: 0=co_comment, 1=co_hashtag, 2=mention
    # co_comment chỉ tạo khi 2 user chung >= 2 video

**comments.parquet**

    cid:int64
    aweme_id:int64
    user_id:int64
    text_raw:string          # nguyên văn, KHÔNG sửa
    text_norm:string         # NFC + lowercase + teencode
    create_time:int64
    digg_count:int32
    reply_count:int32
    lang:string              # vi | unknown
    weak_score:float32       # model toxic tiếng Việt
    weak_label:uint8         # 0/1 theo ngưỡng 0.5
    lex_hit:bool             # trúng từ điển chửi thề
    gold_label:uint8|null    # chỉ có ở tập gán tay

**pairs.parquet** — 12 topology + 2 thuộc tính, chi tiết ở mục 5.

## 5. Pairs — 12 đặc trưng

    common_neighbors, jaccard, adamic_adar, resource_allocation,
    preferential_attachment, shortest_path_len, triadic_closure_count,
    cosine_node_feature, same_community, degree_delta,
    activity_sim, hashtag_overlap

Nhãn: `label=1` cạnh thật; `label=0` mẫu 2-hop cùng bucket bậc ±20%, tỉ lệ 1:3.
Split **theo community_id**, 70/15/15.

## 6. Điều đã kiểm chứng và điều chưa

| Điều | Trạng thái | Bằng chứng |
|---|---|---|
| `search/general/full` trả JSON không cần login | Đã chứng minh | 200, 113.672 byte, 10 item |
| `comment/list` trả JSON + phân trang | Đã chứng minh | 4 trang: 20/20/20/9, `total=138` |
| `user/list` (follower/following) | **Bị chặn** | HTTP 400, `statusCode 10201` |
| `post/item_list` | **Rỗng** | 200, body 0 byte |
| `publish_time` lọc theo thời gian | **Không hiệu lực** | Vẫn trả video 2023 |
| Sau khi login endpoint có đổi không | **Chưa biết** | Cần test lại |

Mục này là phần trung thực nhất của spec. Đừng xoá.

## 7. Source & citation

Dữ liệu thu thập từ TikTok, phục vụ nghiên cứu học thuật, không phát hành lại raw. Trong báo cáo ghi:

- Thời điểm crawl
- Danh sách từ khoá seed
- Số request, số byte
- Giới hạn: circles là nhãn máy, edges là co-engagement, nhãn toxic phần lớn là weak

## 8. Câu hỏi chốt

1. Edge `co_comment` được chấp nhận làm "quan hệ", hay phải là follow thật?
2. Bao nhiêu video là đủ — 500, hay đẩy lên 2.000?
3. `gold_label` gán tay bao nhiêu dòng — 500 hay 1.000?
