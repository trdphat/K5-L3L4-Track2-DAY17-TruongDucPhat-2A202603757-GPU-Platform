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
  <!-- TỰ VIẾT: async chỉ 1 thread; W1 là tính toán, không có await nào để nhường → chạy lần lượt như tuần tự -->
- **W2 processes (đoán 4.0, đo 2.34):**
  <!-- TỰ VIẾT: 16 task ngắn (~90 ms/task), chi phí spawn 8 process + import lại module chiếm phần lớn 0.6 s -->
- **W2 threads (đoán 6.0, đo 7.44):**
  <!-- TỰ VIẾT: sha256 nhả GIL suốt lúc hash → 8 thread chạy thật trên 8 core, không tốn chi phí spawn -->

## 2. Amdahl cho W1 · processes

| n | 1 | 2 | 4 | 8 |
|---|---|---|---|---|
| thời gian (s) | 1.96 | 1.14 | 0.88 | 0.77 |
| S(n) | 1.00 | 1.73 | 2.24 | 2.55 |
| hiệu suất S/n | 100 % | 86 % | 56 % | 32 % |

Fit `S(n) = 1 / (s + (1 − s)/n)` (bình phương tối thiểu trên n = 2, 4, 8): **s ≈ 0.29**. Nếu tính từng điểm: s = 0.16 (n=2), 0.26 (n=4), 0.31 (n=8).

<!-- TỰ VIẾT: s ≈ 0.29 nghĩa là ~29 % thời gian không song song được → trần S = 1/s ≈ 3.4 dù có bao nhiêu process. Phần nối tiếp đó là gì? (spawn process, import lại module, pickle task/kết quả, chỉ 16 task chia cho 8 worker). s tăng theo n nói gì? -->

## 3. Policy A (CPU) so với B (queue)

| | p95 chờ | worker-giây |
|---|---|---|
| A · cpu (kiểu HPA) | 205 s | 292 |
| B · queue | 1 s | 440 |

Cùng trace, cold start 0.32 s từ `results/s1.json`. Trên 6 seed công khai, chi phí queue = 0.78–1.13 × chi phí policy tham chiếu.

<!-- TỰ VIẾT: vì sao policy CPU không scale (worker IO-bound chỉ dùng ~15 % CPU khi bận 100 % → CPU không phản ánh hàng đợi)? Policy queue dùng thêm worker-giây (440 vs 292) nhưng p95 chờ giảm từ 205 s xuống 1 s — đánh đổi này có đáng không với SLO 2 s? Policy queue xử lý worker đang khởi động và scale-down thế nào? -->

## Shard

6000 kiện / 4 process: 6000 đúng một lần, 0 trùng, 0 mất, imbalance 1.02.

<!-- TỰ VIẾT: hai lỗi ban đầu là gì? (hash() của str bị salt khác nhau ở mỗi process → trùng/mất; chia theo kho → HCM chiếm ~45 % kiện) -->
