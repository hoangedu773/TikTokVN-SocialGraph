# TikTokVN-SocialGraph — dataset card

Phiên bản: 1.0 · Thu thập: 2026-12-10 · Ngôn ngữ: tiếng Việt
Định dạng tham chiếu: SNAP `ego-Facebook` (xem `docs/SPEC.md`)

---

## Dataset information

Đồ thị xã hội dựng từ bình luận TikTok Việt Nam quanh ba drama: Trần Hà Linh, Trường Giang, Độ Mixi.
Bốn lớp thực thể: **user** (node), **comment**, **reply**, **video**.

Khác SNAP ở ba điểm — khai báo trước, không phải lỗi:

1. **Không có ego node.** SNAP có một người trung tâm mỗi ego-net. Bộ này đồ thị phẳng.
2. **Circles do máy sinh.** SNAP có circles do người gán. Bộ này Louvain, seed 42.
3. **Cạnh là tương tác, không phải bạn bè.** Hai loại: `kind=0` reply (A trả lời B), `kind=1` co-comment (cùng nằm trong top 40 bình luận nổi bật của một video).

## Dataset statistics

| Chỉ số | Giá trị |
|---|---|
| Nodes (user) | 25.737 |
| Comments | 26.566 |
| Replies | 6.311 |
| Edges | 10.450 |
| — `kind=0` reply | 318 |
| — `kind=1` co-comment | 10.132 |
| Circles | 21 |
| Nodes trong circles | 733 |
| Pairs (train+val+test) | 17.396 |
| — dương | 10.450 |
| — âm | 6.946 |
| Feature/node | 12 |
| Comment có emoji | 9.258 (34,8 %) |
| Comment có emoticon text | 1.548 (5,8 %) |

### Video đã crawl

| Nhãn | aweme_id | total báo cáo | lấy được |
|---|---|---|---|
| THL1 | 7504139810169212178 | 17.729 | 11.286 |
| THL2 | 7471118771936070920 | 1.728 | 1.246 |
| THL3 | 7476705483290692882 | 1.079 | 563 |
| TG1 | 7684719587337719058 | 13.502 | 8.012 |
| TG2 | 7699417221424073985 | 3.149 | 325 |
| TG3 | 7693042070973353217 | 2.981 | 1.940 |
| TG4 | 7700099988080119047 | 2.516 | 446 |
| TG5 | 7688593413242932498 | 1.523 | 368 |
| DM1 | 7355706755701165330 | 1.470 | 795 |
| DM2 | 7546193806241189138 | 1.462 | 475 |
| DM3 | 7454922651987954952 | 1.213 | 459 |
| DM4 | 7546292051952930056 | 1.170 | 402 |
| DM5 | 7546280617172880658 | 992 | 417 |

TikTok trả ít hơn `total` — nền tảng lọc bớt. Con số "lấy được" là thật, không phải ước lượng.

## Files

| File | Nội dung |
|---|---|
| `nodes.parquet` | một dòng / user, kèm chỉ số thô |
| `node_features.parquet` | 12 chiều `feature_0..11` + bản z-score `z_*` |
| `feature_names.json` | tên 12 chiều, ghi thật không ẩn danh |
| `edges.parquet` | `src, dst, weight, kind` |
| `circles.parquet` | `node_id, community_id` |
| `pairs.parquet` | cặp link prediction, 10 đặc trưng topology |
| `stats.json` | toàn bộ số đếm + mean/std của feature |

## Schema

**nodes.parquet**

    node_id:int64            # 0..N-1, sắp theo comment_count giảm dần
    user_id:int64            # id gốc TikTok
    comment_count:int64
    distinct_videos:int64
    total_likes:int64
    max_likes:int64
    reply_received:int64
    mean_text_len:float64
    emoji_rate:float64
    laugh_rate:float64
    active_days:int64
    mean_likes_per_comment:float64
    reply_rate:float64

**node_features.parquet** — 12 chiều

    feature_0   log1p(comment_count)
    feature_1   log1p(distinct_videos)
    feature_2   log1p(total_likes)
    feature_3   log1p(max_likes)
    feature_4   mean_likes_per_comment
    feature_5   reply_rate
    feature_6   log1p(reply_received)
    feature_7   mean_text_len
    feature_8   emoji_rate
    feature_9   laugh_rate
    feature_10  log1p(active_days)
    feature_11  reply_ratio

**edges.parquet** — `src < dst` luôn đúng, không trùng cặp.

**pairs.parquet** — 10 đặc trưng:

    common_neighbors, jaccard, adamic_adar, resource_allocation,
    preferential_attachment, shortest_path_len, triadic_closure,
    cosine_node_feature, same_community, degree_delta

Split theo community (community_id mod 10): 0-6 train, 7-8 val, 9 test. Không rò rỉ chéo split.

## Source

Thu thập qua browser session đã đăng nhập, endpoint:
`/api/comment/list/` và `/api/comment/list/reply/` (tham số `item_id` bắt buộc).

Chỉ phục vụ nghiên cứu học thuật. Không phát hành lại dữ liệu thô, không lưu PII ngoài `user_id`.

## Limitations — đọc trước khi dùng

1. **Đồ thị rất thưa.** 25.737 node, 10.450 cạnh. 21.334 node có bậc 0, tức không nằm trong circles. Chỉ 733 node có community.
2. **Tỉ lệ âm:dương là 1:0,66, không phải 1:3.** Graph quá thưa để lấy đủ cặp âm chất lượng.
3. **Nhãn toxic chưa có.** Cột `label` trong `comments.parquet` đang `null`. Seed 119 dòng đã gán tay nằm ở `data/clean/seed-labels.json`.
4. **Không có follower/following.** Endpoint `/api/user/list/` trả `10201` kể cả khi đã đăng nhập. Xem `docs/feasibility.md`.
5. **Caption video không có.** `item/detail` trả body rỗng; metadata video chưa thu được, nên `video_label` chỉ là mã THL1/TG1/DM1.
