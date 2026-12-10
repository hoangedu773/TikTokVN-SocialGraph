# TikTokVN-SocialGraph

Bộ dữ liệu đồ thị xã hội TikTok Việt Nam, đóng gói theo chuẩn **SNAP ego-Facebook**: node feature vector, cạnh, nhãn nhóm, và bình luận kèm nhãn vi phạm.

Dùng cho bài toán:
- Gợi ý kết bạn (link prediction trên đồ thị người dùng)
- Phát hiện bình luận vi phạm (toxic comment detection tiếng Việt)

## Trạng thái

Đang ở giai đoạn spec. Chưa có dữ liệu crawl.

| Hạng mục | Trạng thái |
|---|---|
| Spec bộ dữ liệu | xong — [docs/SPEC.md](docs/SPEC.md) |
| Đánh giá khả thi crawl | xong — [docs/feasibility.md](docs/feasibility.md) |
| Pipeline crawl & làm sạch | xong — [docs/pipeline-spec.md](docs/pipeline-spec.md) |
| Script crawl | chưa |
| Dữ liệu | chưa |

## Khác SNAP ego-Facebook ở đâu

Ba điểm khác biệt, khai báo trước để người dùng dữ liệu không hiểu nhầm:

1. **Không có ego node.** SNAP có một người trung tâm mỗi ego-net. Bộ này đồ thị phẳng.
2. **Circles do máy sinh.** SNAP có circles do con người gán. Bộ này dùng Louvain.
3. **Cạnh là co-engagement.** SNAP cạnh là quan hệ bạn bè. Bộ này là hai người cùng bình luận một video, hoặc cùng dùng một hashtag.

## Nguồn

Dữ liệu thu thập từ TikTok qua các từ khoá drama, phốt, sao kê, từ thiện của Việt Nam. Chỉ dùng cho nghiên cứu học thuật. Không phát hành lại dữ liệu thô.

## Cấu trúc

    docs/           spec và tài liệu thiết kế
    src/            script crawl, làm sạch, build graph
    data/raw/       JSON nguyên văn từ TikTok (không commit)
    data/clean/     bảng Parquet đã làm sạch (không commit)
    data/processed/ bộ dữ liệu cuối cùng (không commit)

## Giới hạn đã kiểm chứng

Endpoint `/api/user/list/` của TikTok trả `statusCode 10201` khi thiếu chữ ký, nên **không lấy được danh sách follower/following** nếu không đăng nhập. Xem bảng đầy đủ trong [docs/feasibility.md](docs/feasibility.md).
