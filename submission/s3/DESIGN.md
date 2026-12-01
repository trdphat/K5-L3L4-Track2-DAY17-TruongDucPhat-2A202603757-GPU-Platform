# S3 · Scale bộ phân loại ảnh kiện hàng LogiX-VN

Số liệu máy kiểm: [design.yaml](design.yaml) · Manifest: [classifier.yaml](manifests/classifier.yaml), [gateway.yaml](manifests/gateway.yaml)
Bằng chứng: [results/s1.json](../../results/s1.json), [results/s2.json](../../results/s2.json)

## 1. Ứng dụng và tải

- 60 trạm × 5 ảnh/s = **300 req/s** peak · trung bình 100 req/s (peak gấp 3) · SLO p95 **200 ms**
- Đường đi của một request: camera trạm → gateway → classifier (GPU) → kết quả về bộ điều khiển cửa rẽ
- Vì sao tin vào các giả định này:
  <!-- TỰ VIẾT: lý do bạn đã gửi khi chọn 4 số (số trạm, 5 kiện/s, gấp 3, 200 ms) -->

## 2. Nút thắt

- Số từ S1: X_gpu = 18849 img/s (T4, fp16, batch 256), T_cold = 0.32 s
- Số từ S2: W3 async 8.33× (≈114 req/s/process với 8 request song song); W1 processes chỉ 2.16× với 8 process (Amdahl)
  <!-- TỰ VIẾT: tầng nào GPU-, CPU-, IO-bound? 300 req/s so với 18849 img/s → GPU bận bao nhiêu %? Gateway là IO nên dùng async/threads hay processes, dựa trên số S2 nào? -->

## 3. Sizing

| Tầng | λ·share | X | ρ | replicas = ⌈λ/(X·ρ)⌉ | W | L = λW | λ·T_cold |
|---|---|---|---|---|---|---|---|
| gateway | 300 | 114 | 0.7 | 4 | 0.06 s | 18 | 300 × 5 s = 1500 req |
| classifier | 300 | 18849 | 0.5 | 1 | 0.02 s | 6 | 300 × 60 s = 18000 req |

  <!-- TỰ VIẾT: λ·T_cold = 18000 request sẽ dồn lại nếu phải chờ một pod GPU mới → vì vậy cần giữ gì luôn sẵn sàng? -->

## 4. Kiến trúc

  <!-- TỰ VIẾT / VẼ: sơ đồ camera → gateway (Deployment, scale theo concurrency) → classifier (Deployment GPU, scale theo queue_depth).
       Vì sao KHÔNG scale theo CPU? (S2: policy CPU p95 chờ 205 s, policy queue 1 s) -->

## 5. GPU

- 1 × T4, dedicated (`nvidia.com/gpu: 1`)
  <!-- TỰ VIẾT: vì sao T4 đủ? GPU chỉ bận ~1.6 % → có nên time-slicing chung với model khác không? T4 không hỗ trợ MIG. Có nhiều team dùng chung không, quota (Kueue)? -->

## 6. Manifest

- [classifier.yaml](manifests/classifier.yaml): Deployment GPU + Service + KEDA ScaledObject theo queue_depth; readinessProbe `/ready` chỉ đạt sau khi load weights và chạy xong một batch warm-up
- [gateway.yaml](manifests/gateway.yaml): Deployment async IO + Service + KEDA theo số request đang xử lý

## 7. Khi nó hỏng

| Tình huống | Phát hiện bằng | Phản ứng |
|---|---|---|
| Ảnh mờ/thiếu sáng ở một trạm → phân loại sai | tỉ lệ confidence < 0.5 theo station_id | chuyển kiện sang kiểm tra thủ công, báo kỹ thuật |
| Pod GPU mới cold start ~60 s khi tải tăng | queue_depth, p95 > 200 ms, pod Running chưa Ready | giữ min replica ấm, scale theo queue |
| Mất mạng giữa trạm tỉnh và cluster | gateway không nhận request từ station_id > 10 s | trạm dồn kiện vào cửa "chưa phân loại" |

  <!-- TỰ VIẾT: thêm 1–2 câu cho mỗi tình huống bằng lời của bạn -->

## 8. Chi phí

- 1 T4 × 24 h × 0.45 USD = **10.8 USD/ngày** (min = peak = 24 GPU-giờ/ngày)
- 100 req/s × 86400 s = 8.64 M request/ngày → **≈ 0.00125 USD / 1,000 request**
  <!-- TỰ VIẾT: phương án rẻ hơn và cái giá phải trả. Gợi ý: GPU bận ~1.6 % → chạy inference trên CPU, dùng spot T4 (rẻ ~60–70 % nhưng có thể bị thu hồi), hoặc chia sẻ T4 với model khác. Điểm hòa vốn ở đâu? -->
