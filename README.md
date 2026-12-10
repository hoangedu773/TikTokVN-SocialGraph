# TikTokVN-SocialGraph

Bộ dữ liệu đồ thị xã hội TikTok Việt Nam, đóng gói theo chuẩn **SNAP ego-Facebook**: node feature vector, cạnh, nhãn nhóm, và bình luận kèm nhãn vi phạm.

Dùng cho:
- **Gợi ý kết bạn** — link prediction trên đồ thị người dùng
- **Phát hiện bình luận vi phạm** — toxic comment detection tiếng Việt

## Trạng thái

| Hạng mục | Trạng thái |
|---|---|
| Spec bộ dữ liệu | xong — [docs/SPEC.md](docs/SPEC.md) |
| Đánh giá khả thi crawl | xong — [docs/feasibility.md](docs/feasibility.md) |
| Pipeline crawl & làm sạch | xong — [docs/pipeline-spec.md](docs/pipeline-spec.md) |
| Hợp đồng thi hành crawl | xong — [docs/crawl-contract.md](docs/crawl-contract.md) |
| Script crawl + clean + build | xong — `src/` |
| **Dữ liệu** | **xong — [data/processed/README.md](data/processed/README.md)** |
| Nhãn toxic đầy đủ | chưa — mới có 119 dòng seed |

## Số liệu

| Chỉ số | Giá trị |
|---|---|
| Video | 13 |
| Comment | 26.566 |
| Reply | 6.311 |
| User (node) | 25.737 |
| Cạnh | 10.450 |
| Circle (Louvain) | 21 |
| Cặp link prediction | 17.396 |
| Feature/node | 12 |

## Tải về

```bash
git clone https://github.com/hoangedu773/TikTokVN-SocialGraph.git
cd TikTokVN-SocialGraph
python -c "import pandas as pd; print(pd.read_parquet('data/processed/nodes.parquet').head())"
```

Parquet đã commit sẵn — clone là dùng được, không cần crawl lại.

## Khác SNAP ego-Facebook ở đâu

Ba điểm, khai báo trước:

1. **Không có ego node.** SNAP có người trung tâm mỗi ego-net. Bộ này đồ thị phẳng.
2. **Circles do máy sinh.** SNAP có circles do con người gán. Bộ này Louvain seed 42.
3. **Cạnh là tương tác, không phải bạn bè.** `kind=0` là reply (A trả lời B), `kind=1` là co-comment (cùng nằm trong top 40 bình luận nổi bật một video).

## Cấu trúc

    docs/           spec, đánh giá khả thi, hợp đồng crawl, spec nhãn
    src/            clean.py, build_graph.py
    data/raw/       JSON nguyên văn (không commit)
    data/clean/     comments.parquet, replies.parquet, seed-labels.json
    data/processed/ bộ dữ liệu cuối — nodes, edges, circles, pairs, stats

## Chạy lại từ đầu

```bash
python src/clean.py          # raw JSON -> comments.parquet
python src/build_graph.py    # -> nodes/edges/circles/pairs + stats.json
```

Cần `pandas`, `pyarrow`, `networkx`, `python-louvain`, `numpy`.

## Giới hạn đã kiểm chứng

- `/api/user/list/` (follower/following) trả `statusCode 10201` kể cả khi đã đăng nhập. Không lấy được quan hệ bạn bè thật.
- `/api/item/detail/` trả body rỗng — không lấy được caption video.
- TikTok trả ít comment hơn `total` báo. Bảng đối chiếu nằm trong [data/processed/README.md](data/processed/README.md).

Nguồn: TikTok, phục vụ nghiên cứu học thuật. Không phát hành lại dữ liệu thô.
