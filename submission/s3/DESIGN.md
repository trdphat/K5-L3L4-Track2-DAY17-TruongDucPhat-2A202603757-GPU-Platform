# S3 · Scale bộ phân loại ảnh kiện hàng LogiX-VN

Số liệu máy kiểm: [design.yaml](design.yaml) · Manifest: [classifier.yaml](manifests/classifier.yaml), [gateway.yaml](manifests/gateway.yaml)
Bằng chứng: [results/s1.json](../../results/s1.json), [results/s2.json](../../results/s2.json)

## 1. Ứng dụng và tải

- 60 trạm × 5 ảnh/s = **300 req/s** peak · trung bình 100 req/s (peak gấp 3) · SLO p95 **200 ms**
- Đường đi của một request: camera trạm → gateway → classifier (GPU) → kết quả về bộ điều khiển cửa rẽ
- Vì sao tin vào các giả định này:
  Mình dùng 60 trạm, mỗi trạm 5 kiện/s và cao điểm gấp 3 trung bình làm giả định quy hoạch cho một mạng lưới phân loại toàn quốc, nên tải peak là 300 request/s và tải trung bình là 100 request/s. SLO p95 200 ms là yêu cầu thiết kế để trả kết quả trước khi kiện tới cửa rẽ; các giả định này chưa được xác nhận bằng lưu lượng và tốc độ băng chuyền thực tế.

## 2. Nút thắt

- Số từ S1: X_gpu = 18849 img/s (T4, fp16, batch 256), T_cold = 0.32 s
- Số từ S2: W3 async 8.33× (≈114 req/s/process với 8 request song song); W1 processes chỉ 2.16× với 8 process (Amdahl)
  Gateway chủ yếu chờ mạng nên mình chọn async dựa trên W3 đạt 8.33×, thay vì tạo process cho công việc IO; kiểm tra request thuộc CPU, còn classifier dùng GPU cho inference và tiền xử lý ảnh. Tỷ lệ `300/18849 ≈ 1.59%` là tải so với capacity benchmark, chưa phải GPU utilization đo thực tế vì S1 dùng batch 256, còn phục vụ trực tuyến với giới hạn chờ gom batch 10 ms sẽ có batch nhỏ hơn.

## 3. Sizing

| Tầng | λ·share | X | ρ | replicas = ⌈λ/(X·ρ)⌉ | W | L = λW | λ·T_cold |
|---|---|---|---|---|---|---|---|
| gateway | 300 | 114 | 0.7 | 4 | 0.06 s | 18 | 300 × 5 s = 1500 req |
| classifier | 300 | 18849 | 0.5 | 1 | 0.02 s | 6 | 300 × 60 s = 18000 req |

Nếu không còn classifier Ready và phải chờ pod mới 60 s, lượng request đến trong thời gian đó có thể lên tới `300 × 60 = 18000`, nên mình giữ ít nhất một replica đã load weights và warm-up luôn sẵn sàng. Mốc 60 s là giả định cho cả quá trình khởi động pod, gồm kéo image và khởi tạo container; S1 chỉ đo phần load model và batch đầu tiên khoảng 0.32 s, còn X và W trong bảng cần được kiểm chứng lại khi chạy dịch vụ trực tuyến.

## 4. Kiến trúc

```mermaid
flowchart LR
  C["Camera tại 60 trạm"] --> G["Gateway Deployment<br/>async IO · 2–6 replicas<br/>KEDA: concurrency"]
  G --> S["Classifier Service"]
  S --> P["Classifier Deployment<br/>T4 · 1–2 replicas<br/>KEDA: queue_depth"]
  P --> R["Kết quả về bộ điều khiển cửa rẽ"]
```

Mình scale gateway theo request đang xử lý và classifier theo hàng đợi để tín hiệu bám vào lượng công việc cần phục vụ. Trong mô phỏng S2, policy CPU có p95 chờ 205 s còn policy queue chỉ 1 s, vì CPU thấp không phản ánh đúng tình trạng worker đang bận chờ IO.

## 5. GPU

- 1 × T4, dedicated (`nvidia.com/gpu: 1`)
  Mình chọn một T4 dedicated làm phương án ban đầu vì capacity S1 cao hơn nhiều tải peak dự kiến, đồng thời giữ riêng GPU để hạn chế tranh chấp tài nguyên khi kiểm chứng SLO. [T4 không hỗ trợ MIG](https://docs.nvidia.com/datacenter/cloud-native/openshift/24.6.1/time-slicing-gpus-in-openshift.html); nếu nhiều team dùng chung, có thể thử time-slicing kèm quota qua Kueue và đo lại p95, vì time-slicing không cách ly bộ nhớ hay lỗi giữa các workload ([NVIDIA GPU sharing](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/gpu-sharing.html), [Kueue ClusterQueue](https://kueue.sigs.k8s.io/docs/concepts/cluster_queue/)).

## 6. Manifest

- [classifier.yaml](manifests/classifier.yaml): Deployment GPU + Service + KEDA ScaledObject theo queue_depth; readinessProbe `/ready` chỉ đạt sau khi load weights và chạy xong một batch warm-up
- [gateway.yaml](manifests/gateway.yaml): Deployment async IO + Service + KEDA theo số request đang xử lý

## 7. Khi nó hỏng

| Tình huống | Phát hiện bằng | Phản ứng |
|---|---|---|
| Ảnh mờ/thiếu sáng ở một trạm → phân loại sai | tỉ lệ confidence < 0.5 theo station_id | chuyển kiện sang kiểm tra thủ công, báo kỹ thuật |
| Pod GPU mới cold start ~60 s khi tải tăng | queue_depth, p95 > 200 ms, pod Running chưa Ready | giữ min replica ấm, scale theo queue |
| Mất mạng giữa trạm tỉnh và cluster | gateway không nhận request từ station_id > 10 s | trạm dồn kiện vào cửa "chưa phân loại" |

- **Ảnh mờ hoặc thiếu sáng:** Mình theo dõi tỷ lệ confidence thấp theo từng `station_id` để khoanh vùng camera cần kiểm tra. Khi tỷ lệ này tăng đột biến, chuyển kiện sang kiểm tra thủ công và yêu cầu kỹ thuật kiểm tra ánh sáng, vệ sinh hoặc chỉnh camera.
- **Classifier cold start:** Pod Running chưa chắc đã phục vụ được, nên chỉ đưa request tới pod có `/ready` thành công sau load weights và warm-up. Giữ một replica ấm giúp tránh chờ khởi động khi vận hành bình thường nhưng chưa bảo vệ được khi replica duy nhất hỏng; nếu quá tải thì giảm tốc băng chuyền hoặc chuyển kiện sang luồng dự phòng trong lúc chờ thêm capacity.
- **Trạm mất mạng:** Khi không nhận request từ một trạm quá 10 s hoặc trạm ghi nhận timeout, chuyển kiện tại đó sang cửa “chưa phân loại”. Khi kết nối phục hồi, xử lý lại theo mã kiện để tránh áp dụng trùng kết quả.

## 8. Chi phí

- Với giá giả định 0.45 USD/GPU-giờ: 1 T4 × 24 h × 0.45 USD = **10.8 USD/ngày**, chỉ tính GPU ở cấu hình dự kiến cho tải 300 req/s; nếu KEDA bật replica GPU thứ hai thì cộng thêm 0.45 USD cho mỗi giờ replica đó chạy.
- 100 req/s × 86400 s = 8.64 M request/ngày → **≈ 0.00125 USD / 1,000 request**
  Phương án CPU chỉ rẻ hơn nếu benchmark mới xác nhận tổng chi phí CPU dưới 10.8 USD/ngày mà vẫn đáp ứng peak 300 request/s và p95 200 ms; hiện chưa có phép đo CPU để xác định điểm hòa vốn. Chia sẻ T4 với model khác cũng có thể giảm chi phí phân bổ nhưng phải đo lại độ trễ khi tranh chấp tài nguyên, đồng thời bổ sung chi phí gateway, mạng và lưu trữ vào phép so sánh.
