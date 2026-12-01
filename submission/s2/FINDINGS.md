# S2 · Findings

Bằng chứng: [predictions.yaml](predictions.yaml) (commit `7fa0aec`, trước matrix) · [matrix.json](../../results/s2/matrix.json) · [scale_w1_processes.json](../../results/s2/scale_w1_processes.json) · [shard.json](../../results/s2/shard.json) · [autoscale_cpu_sim.json](../../results/s2/autoscale_cpu_sim.json) · [autoscale_queue_sim.json](../../results/s2/autoscale_queue_sim.json) · [s2.json](../../results/s2.json)
Laptop: Windows 11, 12 CPU, Python 3.13 · n_workers = 8

## 1. Dự đoán so với số đo (speed-up so với tuần tự, n = 8)

| | threads (đoán → đo) | processes (đoán → đo) | async (đoán → đo) |
|---|---|---|---|
| W1 Python thuần | 1.0 → 1.10 | 2.5 → 2.16 | 2.5 → **1.03** |
| W2 sha256 (C) | 6.0 → 7.44 | 4.0 → 2.34 | 1.0 → 1.02 |
| W3 IO 60 ms | 7.0 → 8.03 | 5.0 → 5.13 | 7.5 → 8.33 |

Các ô đoán sai và vì sao:

- **W1 async (đoán 2.5, đo 1.03):**
  Mình dự đoán quá cao vì các coroutine W1 chạy phép tính Python trên cùng một thread và không có `await` để nhường event loop. Vì vậy async gần như vẫn thực hiện tuần tự, phù hợp với speed-up chỉ 1.03×.
- **W2 processes (đoán 4.0, đo 2.34):**
  W2 chỉ có 16 task, mỗi task khoảng 87 ms theo số đo tuần tự, nên chi phí tạo 8 process theo `spawn`, import module và truyền task/kết quả làm giảm lợi ích chạy song song. Tổng thời gian còn 0.599 s, tương ứng 2.34×, nhưng phép đo này chưa tách riêng từng loại overhead.
- **W2 threads (đoán 6.0, đo 7.44):**
  Mỗi task gọi SHA-256 trên các block 1 MB bằng thư viện C có nhả GIL, nên các thread có thể tính toán song song trên nhiều core. Không phải tạo process mới và pickle dữ liệu giúp threads đạt 7.44×, cao hơn mức mình dự đoán 6×.

## 2. Amdahl cho W1 · processes

| n | 1 | 2 | 4 | 8 |
|---|---|---|---|---|
| thời gian (s) | 1.96 | 1.14 | 0.88 | 0.77 |
| S(n) | 1.00 | 1.73 | 2.24 | 2.55 |
| hiệu suất S/n | 100 % | 86 % | 56 % | 32 % |

Fit `S(n) = 1 / (s + (1 − s)/n)` (bình phương tối thiểu trên n = 2, 4, 8): **s ≈ 0.29**. Nếu tính từng điểm: s = 0.16 (n=2), 0.26 (n=4), 0.31 (n=8).

Fit cho s ≈ 0.29 nghĩa là phần thời gian không được hưởng lợi từ song song tương đương khoảng 29%, cho trần lý tưởng 1/s ≈ 3.4×; trong bài này, nó gộp ảnh hưởng của spawn, import, pickle và số task hữu hạn. Giá trị s suy ra tăng từ 0.16 lên 0.31 khi tăng worker cho thấy overhead thay đổi theo n, nên đây là mô hình xấp xỉ cho cấu hình đo, không phải một tỉ lệ nối tiếp cố định.

## 3. Policy A (CPU) so với B (queue)

| | p95 chờ | worker-giây |
|---|---|---|
| A · cpu (kiểu HPA) | 205 s | 292 |
| B · queue | 1 s | 440 |

Cùng trace, cold start 0.32 s từ `results/s1.json`. Trên 6 seed công khai, chi phí queue = 0.78–1.13 × chi phí policy tham chiếu.

Trong mô phỏng, worker IO-bound dù bận hết công suất cũng chỉ dùng khoảng 15% CPU nên policy CPU không tăng worker; policy queue dùng 440 thay vì 292 worker-giây nhưng giảm p95 chờ từ 205 s xuống 1 s, đáng đổi để đạt SLO chờ 2 s. Policy queue tính cả worker đang khởi động để tránh cấp thêm trùng, không tăng worker cho burst có thể tự giải phóng trong thời gian cold start và trì hoãn scale-down bằng cửa sổ `max(cold_s, 10 s)`.

## Shard

6000 kiện / 4 process: 6000 đúng một lần, 0 trùng, 0 mất, imbalance 1.02.

Hai vấn đề ban đầu là `hash()` của chuỗi bị salt khác nhau giữa các process khiến một kiện có thể bị nhận trùng hoặc bỏ sót, còn chia theo mã kho khiến HCM với khoảng 45% số kiện làm lệch tải. Mình dùng toàn bộ mã kiện làm khóa và `crc32` ổn định giữa các process; kiểm tra lại cho 6000 kiện đúng một lần, không trùng/mất và imbalance 1.02.
