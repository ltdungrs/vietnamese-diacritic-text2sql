# HƯỚNG DẪN GẮN NHÃN — kiểm định bộ phân loại lỗi H6 (PREREG D24)

## Định nghĩa 4 lớp (theo D22(a), A-H6-2 / A-H6-4) — mỗi dòng chọn ĐÚNG MỘT lớp

- `schema` — câu SQL dự đoán dùng **tập bảng** hoặc **tập cột** khác với câu SQL chuẩn (gold): sai bảng, sai cột, thiếu hoặc thừa bảng/cột; JOIN sang nhầm bảng cũng tính vào đây.
- `value` — bảng và cột giống hệt gold, nhưng **giá trị hằng (literal)** khác: chuỗi hoặc số trong WHERE/HAVING/LIMIT…; ví dụ giá trị sai, viết sai chính tả, chép giá trị mà mất dấu tiếng Việt, sai con số.
- `structure` — bảng, cột và giá trị hằng đều khớp gold, nhưng **hình dạng câu truy vấn** sai: hàm gộp (COUNT/SUM/AVG…), GROUP BY, chiều ORDER BY, truy vấn lồng, phép tập hợp (UNION/INTERSECT/EXCEPT), DISTINCT, điều kiện JOIN, toán tử so sánh.
- `unparsable` — câu dự đoán rỗng, hoặc không phải một câu SQLite phân tích cú pháp được.

## Quy tắc ưu tiên "schema trước"

Nếu một dòng có nhiều loại lỗi cùng lúc, chọn theo thứ tự: **schema > value > structure**. Nghĩa là: kiểm tra bảng/cột TRƯỚC; chỉ khi bảng và cột đã khớp hoàn toàn mới xét giá trị hằng; chỉ khi cả giá trị hằng cũng khớp mới xét cấu trúc. (`unparsable` chỉ dùng khi câu dự đoán rỗng hoặc không đọc được thành SQL.)

## Cách gắn nhãn

1. Mở `annotation_user.csv` (cùng thư mục này) bằng Excel/LibreOffice, mã hoá UTF-8.
2. Với mỗi dòng: đọc `question` (câu hỏi tiếng Việt **đúng như mô hình đã nhận** — đã bị bỏ dấu), so sánh `predicted_sql` (câu mô hình sinh ra) với `gold_sql` (câu chuẩn), tham khảo `schema_excerpt` (định nghĩa các bảng liên quan, có chú thích tên cột tiếng Việt).
3. Điền vào cột `user_class` đúng một trong 4 giá trị, viết thường, không dấu cách: `schema`, `value`, `structure`, `unparsable`.
4. Nếu phân vân, vẫn chọn một lớp theo quy tắc ưu tiên ở trên, rồi ghi lý do vào `user_note` (tuỳ chọn).
5. Không sửa các cột khác, không đổi thứ tự hay xoá dòng. Lưu lại đúng định dạng CSV.
6. Gắn nhãn **cả 200 dòng**. Script tính toán sẽ TỪ CHỐI chạy nếu còn dòng nào trống hoặc sai giá trị.

## Nhãn tự động bị ẨN (blind)

- File này **không chứa** lớp do bộ phân loại tự động (sqlglot) gán. Đây là chủ ý: anh/chị là người chấm duy nhất, và kết quả là **độ đồng thuận giữa người chấm và bộ phân loại tự động** (kiểm định bộ phân loại H6), **không phải** độ tin cậy giữa hai người chấm.
- **Không mở** `03_derived/h6_manual_audit_sample.csv` (cột `auto_class`) hay `03_derived/analyze_extra.json` cho tới khi gắn nhãn xong cả 200 dòng.
- Sau khi đã xem nhãn tự động, **không sửa lại** nhãn của mình; chỗ bất đồng được báo cáo nguyên trạng.

## Sau khi gắn xong

Chạy (từ thư mục `03_derived/h6_kappa`):

```
D:\f16_tools\venv_prompts\Scripts\python.exe -I kappa_compute.py private\annotation_user.csv
```

Kết quả: Cohen's kappa + khoảng tin cậy 95% (bootstrap), tỉ lệ đồng thuận thô (%), và ma trận nhầm lẫn 4×4.

## Lưu ý bảo mật dữ liệu

File CSV chứa văn bản bộ dữ liệu và câu SQL do mô hình sinh ra (giấy phép chưa rõ, không nằm trong bản phát hành công khai) — thư mục `private/` đã được gitignore, **không commit**.
