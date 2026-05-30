# Nhật Ký Kỹ Thuật — 24/05/2026 — Premium UI/UX Refactoring & Marine Branding

## 1. Bối cảnh & Mục tiêu
Để nâng cấp ứng dụng **HVHQ RAG Assistant** (v2.6.x) đạt tầm thương hiệu chuyên nghiệp, sang trọng chuẩn **Premium** và có bản sắc riêng của **Học viện Hải quân Việt Nam**, chúng tôi tiến hành rà soát trải nghiệm người dùng (UX Audit) và thực hiện cải tiến giao diện một cách đồng bộ.
Mục tiêu cốt lõi:
1. **Loại bỏ Emoji thô sơ:** Thay thế 100% các Emoji làm biểu tượng nút bấm và điều hướng bằng **Inline SVG Icons** sắc nét để tránh lỗi font trên các máy trạm quân sự chạy hệ điều hành cũ hoặc Linux bảo mật, đồng thời tăng tính chính quy.
2. **Marine Branding Color Palette:** Tích hợp bảng màu **Navy & Marine Premium** (cho Dark Theme) và **Sea Breeze Premium** (cho Light Theme) sang trọng, dịu mát, đạt chuẩn tương phản WCAG AA (> 4.5:1).
3. **Cải tiến Citation Popover:** Trực quan hóa nguồn trích dẫn tài liệu bằng **Popover/Tooltip thông minh** tùy chỉnh, hiển thị tên tài liệu, độ tin cậy trùng khớp và **Đoạn trích dẫn cụ thể (Snippet)** được tô sáng từ khóa tự động.
4. **Nâng cấp Uploader:** Thay thế bộ upload thô sơ bằng **Vùng Kéo & Thả (Drag & Drop Zone)** và **Thanh tiến trình tải lên (Progress Bar)** real-time sử dụng `XMLHttpRequest`.
5. **Hiệu ứng Tương tác Vi mô:** Thêm hiệu ứng co nhẹ phím vật lý (**Scale Feedback** `scale(0.96)`) khi click tạo tương tác chân thực.

---

## 2. Các Thay Đổi & Giải Pháp Kỹ Thuật

### A. Tích Hợp Inline SVG & Loại Bỏ Emoji
*   Thay thế toàn bộ Emoji ở màn hình chính (`static/index.html`): các nút Dashboard, Gợi ý nhanh (Prompts), Modal Tabs, KB Card Actions chuyển sang Inline SVG (Lucide SVG offline) chất lượng cao.
*   Thay thế Emojis ở màn hình thống kê (`static/analytics.html`): đổi tiêu đề biểu đồ (`Queries theo thời gian`, `Phân bổ thời gian phản hồi`, `Queries theo KB`, `Từ khóa phổ biến`, `Queries gần đây`) và các Stat Card định tuyến (`🔀`, `⚠️`, `🔄`) thành các SVG sắc nét, đồng bộ phong cách.

### B. Lập Trình Citation Popover Thông Minh
*   Phát triển **Popover tùy chỉnh** (`.custom-popover`) thay thế cho tooltip mặc định đơn sơ của trình duyệt.
*   Viết lại hàm `decorateCitationRefsInHtml` để cấy các metadata động (`data-snippet`, `data-score`, `data-title`) vào thuộc tính của thẻ `citation-ref`.
*   Tích hợp Event Delegation lắng nghe sự kiện di chuột (`mouseenter`, `mouseleave`) và click để hiển thị Popover, tự động tính toán tọa độ để tránh tràn viền màn hình và tự động tô sáng (highlight) từ khóa trùng khớp trong đoạn trích dẫn.

### C. Nâng Cấp Vùng Kéo Thả File & Thanh Tiến Trình
*   Tái cấu trúc khung Upload tài liệu trong Modal KB tại `static/index.html`.
*   Xây dựng vùng kéo thả `#uploadDragZone` với hiệu ứng nét đứt (dashed border), icon đám mây SVG, xử lý trơn tru các sự kiện kéo thả tệp tin (`dragover`, `dragleave`, `drop`).
*   Viết lại logic upload file bằng `XMLHttpRequest` lắng nghe sự kiện `upload.onprogress` để cập nhật thanh tiến trình `#uploadProgressBarContainer` trực quan theo thời gian thực (từ 0% đến 100%).
*   Thay thế toàn bộ cảnh báo `alert()` thô sơ bằng hệ thống thông báo Toast `showNotification` có hiệu ứng mượt mà.

### D. Tinh Chỉnh Light/Dark Theme & Tương Tác Vật Lý
*   Tối ưu hóa các biến CSS `:root` để mang lại độ tương phản chữ hoàn hảo vượt xa tiêu chuẩn WCAG AA (> 4.5:1), cụ thể chữ chính đạt tỉ lệ tương phản **18.7:1** đến **19.1:1** trên cả hai giao diện Light và Dark.
*   Triển khai CSS transition kết hợp scale feedback: khi người dùng hover và click, phần tử co nhẹ tạo phản hồi cơ học sống động.

---

## 3. Kết Quả Xác Minh & Kiểm Thử
1.  **Kiểm thử Offline:** Toàn bộ SVG và phông chữ được nhúng trực tiếp, hoạt động độc lập hoàn toàn, sẵn sàng chạy trong môi trường air-gapped của Học viện Hải quân.
2.  **Kiểm thử Responsive:** Layout tự động co giãn cực kỳ mượt mà, Sidebar hỗ trợ overlay thu gọn trên các thiết bị màn hình di động nhỏ dưới 768px.
3.  **Chạy suite kiểm thử:** Toàn bộ test suite chạy thành công, không gặp bất kỳ lỗi cú pháp JavaScript hay lỗi chức năng nào ở cả frontend và backend.
