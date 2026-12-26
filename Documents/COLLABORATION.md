# Làm việc chung trong CS406

[Thành viên và mục tiêu](../README.md) · [Quyết định](DECISIONS.md) · [Hồ sơ dữ liệu](../data/DATA-CARD.md) · [Tiến độ](PROGRESS.md)

## Phạm vi bàn giao

Đầu ra trực tiếp của ứng dụng là ảnh xếp hạng kèm nguồn. Các thí nghiệm tìm đoạn và hỏi đáp kiểm tra khả năng dùng thông tin ảnh trong ứng dụng. [Kiến trúc](ARCHITECTURE.md) phân biệt mã chạy tại máy, ví dụ đóng gói và dữ liệu từ các lượt chạy đã lưu.

| Khi thay đổi | Nội dung cần đối chiếu |
|---|---|
| Tiền xử lý và định danh | [Nguồn ảnh, mã băm và vị trí trong bài](Foundation/README.md). Kiểm tra ảnh trùng, ảnh hỏng và thứ tự giữa mã ảnh với hàng đặc trưng. |
| Mô hình và đánh giá | [Đơn vị đánh giá](EXPERIMENTS.md), phiên bản dữ liệu, tham số, mốc so sánh, phép chấm và mức bất định. Giữ biên nhận cũ khi có lượt mới. |
| Notebook và báo cáo | [Kết quả lưu trong kho](../results/README.md), liên kết tương đối, mã cấu hình, mẫu số và đơn vị. Giải thích sai khác giữa các mốc trong [tiến độ](PROGRESS.md). |

## Quy trình cộng tác

Theo [hướng dẫn đóng góp](../.github/CONTRIBUTING.md), xác định người phụ trách và đầu ra trên issue. Nhánh `Khang` dùng để bàn giao thay đổi qua pull request trước khi nhập vào `main`. Đối chiếu phần sửa với kết quả kiểm thử, ghi rõ giới hạn của lần chạy và yêu cầu thành viên khác rà soát.

Kho mã chỉ lưu tài liệu và dữ liệu đã được phép chia sẻ. Các gói dữ liệu được quản lý bằng Git LFS. Giữ nguyên [thông tin nguồn và giấy phép](THIRD_PARTY_NOTICES.md), phiên bản, mã băm và biên nhận. Đường dẫn cá nhân, thông tin xác thực, trọng số và bộ nhớ đệm nằm ngoài kho.
