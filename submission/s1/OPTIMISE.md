# S1 · Tối ưu pipeline trên một GPU

GPU: Tesla T4 (sm_75, 15 GB) · Colab · torch 2.14.1+cu130 · 2 vCPU
Bằng chứng: `results/s1/bench_*.json`, `results/s1/profile_baseline_summary.json`, `results/s1.json`

## Baseline

- Profile (per step, median): chờ dữ liệu 6.6 ms · move+compute 18.1 ms
- Train: 655 img/s · Infer: 1736 img/s · p95 3.92 ms · cold 0.2 s
- Nhận xét nút thắt ban đầu:
  Phần move+compute chiếm 18.1/24.7 ms, khoảng 73% thời gian một bước, nhưng đã gồm truyền dữ liệu và overhead chứ chưa phải thời gian GPU thuần. Infer chỉ đạt 1736 img/s trong khi riêng `infer_step` tương đương khoảng 4491 img/s ở batch 16, cho thấy việc lấy dữ liệu, tiền xử lý trên CPU, truyền H2D và thu kết quả vẫn làm pipeline chậm.

## Tag `gpu-preproc`

- **Nút thắt mình thấy (trước khi sửa):**
  Trong baseline, `__getitem__` tạo ảnh PIL, resize 32→64, chuyển sang tensor fp32 và normalize cho từng ảnh ngay trên CPU. Với `NUM_WORKERS = 0`, các việc này chạy nối tiếp trên luồng lấy dữ liệu và khiến GPU phải chờ.
- **Mình đổi gì:** Dataset trả về tensor uint8 32×32 thô (bỏ PIL resize + ToTensor + Normalize trên CPU); thêm `gpu_preprocess` làm resize bilinear 32→64 + normalize trên GPU, gọi trong `train_one_epoch` và `infer_step`.
- **Số trước → sau:** train 655 → 1132 img/s (1.73×) · infer 1736 → 3704 img/s (2.13×) · p95 3.92 → 4.45 ms · agreement 0.998
- **Vì sao:**
  Mỗi ảnh truyền qua PCIe giảm từ `3 × 64 × 64 × 4 = 49152 byte` xuống `3 × 32 × 32 = 3072 byte`, tức nhỏ hơn 16 lần. p95 tăng nhẹ vì resize và normalize chuyển vào `infer_step` được tính giờ, còn throughput toàn pipeline tăng hơn hai lần nhờ giảm việc trên CPU và dữ liệu truyền.

## Tag `infer-batch`

- **Nút thắt mình thấy (trước khi sửa):**
  Sau khi chuyển tiền xử lý lên GPU, infer đạt 3704 img/s, đã khá gần mức khoảng 4297 img/s tính từ batch 16 và p50 3.72 ms của `infer_step`. Batch nhỏ còn hạn chế mức khai thác GPU và khiến chi phí gọi Python, launch kernel và đồng bộ lặp lại nhiều lần trên mỗi ảnh.
- **Mình đổi gì:** `INFER_BATCH` 16 → 256.
- **Số trước → sau:** infer 3704 → 8749 img/s (2.36× so với bước trước, 5.04× so với baseline) · p95 4.45 → 25.86 ms · agreement 0.996 · train 1132 → 997 img/s (code train không đổi)
- **Vì sao:**
  Batch 256 chia chi phí gọi kernel cho nhiều ảnh và cung cấp thêm công việc song song, nên throughput tăng dù p95 mỗi batch lên 25.86 ms; con số này thấp hơn 200 ms nhưng chưa gồm thời gian chờ gom batch và mạng nên chưa chứng minh đạt SLO đầu cuối. Train giảm 1132→997 img/s dù code train giữ nguyên, đồng thời fingerprint cho thấy đổi phiên/máy Colab, nên chưa thể quy mức giảm đó cho việc đổi batch infer.

## Tag `amp`

- **Nút thắt mình thấy (trước khi sửa):**
  Model vẫn tính bằng fp32 nên chưa khai thác đường tính toán Tensor Core fp16 của T4. Vì vậy, AMP là bước thử phù hợp sau khi đã tăng batch và giảm chi phí cấp dữ liệu.
- **Mình đổi gì:** `torch.autocast(fp16)` + `GradScaler` trong train; `torch.autocast(fp16)` trong `infer_step`.
- **Số trước → sau:** infer 8749 → 18849 img/s (10.86× so với baseline) · p95 25.86 → 9.83 ms · train 997 → 1046 img/s · agreement 0.996
- **Vì sao:**
  Autocast cho các phép convolution và nhân ma trận phù hợp chạy bằng fp16, có thể khai thác Tensor Core của T4 và giảm lượng dữ liệu trung gian. Điều này phù hợp với kết quả infer tăng 8749→18849 img/s, trong khi agreement vẫn đạt 0.996.

## Thay đổi KHÔNG giúp gì (bắt buộc)

- **Tag:** `amp`, phần train
- **Mình kỳ vọng:**
  Kỳ vọng kỹ thuật khi thử AMP là train cũng tăng rõ rệt nhờ giảm chi phí convolution và nhân ma trận. Repo chưa lưu một mức tăng dự đoán định lượng trước khi đo, nên mình không coi kết quả infer là bằng chứng rằng train phải tăng tương ứng.
- **Số đo thực tế:** train 997 → 1046 img/s (+5 %), nhỏ hơn chênh lệch giữa hai lượt cùng code train trên các phiên/máy Colab khác nhau (1132 vs 997, ~12 %).
- **Giải thích vì sao không giúp:**
  Với batch train 16, kết quả gợi ý overhead Python, launch kernel, optimizer và đồng bộ do `loss.item()` mỗi bước chiếm phần đáng kể mà fp16 không loại bỏ. Mức tăng khoảng 5% chưa đủ để kết luận AMP cải thiện train ổn định; cần profile sau AMP và đo lặp trong cùng môi trường để xác định phần giới hạn.

## Kết luận

- Tag chọn để export: `amp` (infer 18849 img/s, p95 9.83 ms, batch 256)
- Nếu chỉ được sửa một thứ, mình chọn chuyển tiền xử lý lên GPU vì profile ghi nhận 6.6 ms chờ dữ liệu mỗi bước và benchmark xác nhận train tăng 1.73×, infer tăng 2.13×. Đây là thay đổi cải thiện cả hai đường chạy, đồng thời giảm kích thước dữ liệu H2D 16 lần.
- Cold start 0.32 s gồm: load state_dict + chuyển model lên GPU + batch đầu tiên (không có compile).
