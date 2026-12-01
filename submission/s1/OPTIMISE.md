# S1 · Tối ưu pipeline trên một GPU

GPU: Tesla T4 (sm_75, 15 GB) · Colab · torch 2.14.1+cu130 · 2 vCPU
Bằng chứng: `results/s1/bench_*.json`, `results/s1/profile_baseline_summary.json`, `results/s1.json`

## Baseline

- Profile (per step, median): chờ dữ liệu 6.6 ms · move+compute 18.1 ms
- Train: 655 img/s · Infer: 1736 img/s · p95 3.92 ms · cold 0.2 s
- Nhận xét nút thắt ban đầu:
  <!-- TỰ VIẾT: phần nào lớn hơn trong ~25 ms/step? Infer 1736 img/s trong khi GPU riêng (16 ảnh / 3.56 ms) ≈ 4500 img/s → thời gian còn lại đi đâu? -->

## Tag `gpu-preproc`

- **Nút thắt mình thấy (trước khi sửa):**
  <!-- TỰ VIẾT: CPU làm gì cho từng ảnh trong __getitem__? -->
- **Mình đổi gì:** Dataset trả về tensor uint8 32×32 thô (bỏ PIL resize + ToTensor + Normalize trên CPU); thêm `gpu_preprocess` làm resize bilinear 32→64 + normalize trên GPU, gọi trong `train_one_epoch` và `infer_step`.
- **Số trước → sau:** train 655 → 1132 img/s (1.73×) · infer 1736 → 3704 img/s (2.13×) · p95 3.92 → 4.45 ms · agreement 0.998
- **Vì sao:**
  <!-- TỰ VIẾT: dữ liệu qua PCIe nhỏ đi mấy lần? Vì sao p95 tăng nhẹ dù throughput gấp đôi? -->

## Tag `infer-batch`

- **Nút thắt mình thấy (trước khi sửa):**
  <!-- TỰ VIẾT: infer 3704 img/s đã gần trần GPU ở batch 16 → cái gì giới hạn? -->
- **Mình đổi gì:** `INFER_BATCH` 16 → 256.
- **Số trước → sau:** infer 3704 → 8749 img/s (5.04×) · p95 4.45 → 25.86 ms · agreement 0.996 · train 1132 → 997 img/s (code train không đổi)
- **Vì sao:**
  <!-- TỰ VIẾT: batch lớn giúp GPU thế nào? p95 tăng vì sao, có ổn với SLO 200 ms không? Train giảm dù code không đổi nói gì về độ dao động giữa các lần đo? -->

## Tag `amp`

- **Nút thắt mình thấy (trước khi sửa):**
  <!-- TỰ VIẾT: đang tính bằng fp32, T4 có tensor core cho kiểu nào? -->
- **Mình đổi gì:** `torch.autocast(fp16)` + `GradScaler` trong train; `torch.autocast(fp16)` trong `infer_step`.
- **Số trước → sau:** infer 8749 → 18849 img/s (10.86× so với baseline) · p95 25.86 → 9.83 ms · train 997 → 1046 img/s · agreement 0.996
- **Vì sao:**
  <!-- TỰ VIẾT: tensor core fp16 tăng tốc phép tính nào? -->

## Thay đổi KHÔNG giúp gì (bắt buộc)

- **Tag:** `amp`, phần train
- **Mình kỳ vọng:**
  <!-- TỰ VIẾT: bạn đã nghĩ train nhanh lên bao nhiêu? -->
- **Số đo thực tế:** train 997 → 1046 img/s (+5 %), nhỏ hơn mức dao động giữa hai lần đo cùng code train (1132 vs 997, ~12 %).
- **Giải thích vì sao không giúp:**
  <!-- TỰ VIẾT: batch 16 → step train tốn thời gian chủ yếu ở đâu (tính toán hay overhead Python/launch kernel, .item() mỗi step)? fp16 chỉ tăng tốc phần nào? -->

## Kết luận

- Tag chọn để export: `amp` (infer 18849 img/s, p95 9.83 ms, batch 256)
- Nếu chỉ được sửa một thứ, mình chọn ___ vì profile cho thấy ___
  <!-- TỰ VIẾT -->
- Cold start 0.32 s gồm: load state_dict + chuyển model lên GPU + batch đầu tiên (không có compile).
