# Báo cáo cá nhân · Lab 17

> Báo cáo tổng hợp kết quả S1–S3 và dẫn đến bằng chứng trong repo; số đo benchmark, kết quả mô phỏng và giả định thiết kế được phân biệt trong từng phần.

## 1. Thông tin học viên

- Họ và tên: Truong Duc Phat
- MSSV: 2A202603757
- Lớp: Chưa được cung cấp; cần xác nhận lớp cụ thể trong K5, L3/L4.
- Email: Chưa được cung cấp.
- Link repo bài nộp: https://github.com/trdphat/K5-L3L4-Track2-DAY17-TruongDucPhat-2A202603757-GPU-Platform
- Ngày học Day17 theo lịch lớp: Chưa được xác nhận từ lịch lớp/LMS.
- Môi trường S1 và laptop S2: S1 trên Colab Tesla T4 (driver 580.82.07, CUDA 13.0, torch 2.14.1+cu130); S2 trên laptop Windows 11, 12 CPU, Python 3.13
- Nguồn S1: số đo GPU của mình trên Colab T4 (không dùng fixture)

## 2. Tóm tắt cách làm

Luồng thực hiện đi từ profile và tối ưu GPU trong [OPTIMISE.md](../../submission/s1/OPTIMISE.md), sang so sánh cách chạy song song, shard và autoscale trong [FINDINGS.md](../../submission/s2/FINDINGS.md), rồi dùng kết quả để thiết kế hai tầng trong [DESIGN.md](../../submission/s3/DESIGN.md). CP1–CP4 có bằng chứng môi trường và kết quả trong repo; CP5 có tài liệu, manifest và báo cáo, nhưng chưa triển khai dịch vụ để kiểm chứng SLO đầu cuối và còn thông tin cá nhân cần xác nhận ở mục 1.

## 3. Kết quả và bằng chứng

**S1:** [STACK.md](../../submission/s1/STACK.md) và [OPTIMISE.md](../../submission/s1/OPTIMISE.md) giải thích baseline cùng ba tag `gpu-preproc`, `infer-batch`, `amp`; bằng chứng gồm [raw benchmark](../../results/s1/), [profile summary](../../results/s1/profile_baseline_summary.json) và [s1.json](../../results/s1.json) export từ `amp`, đạt 18849 img/s, cao hơn baseline 10.86×.

**S2:** [predictions.yaml](../../submission/s2/predictions.yaml) có commit cuối `7fa0aec` trước matrix; [FINDINGS.md](../../submission/s2/FINDINGS.md) dẫn bằng chứng spawn, matrix 12/12 ô, scaling, shard không mất/trùng và so sánh policy, với kết quả tổng hợp trong [s2.json](../../results/s2.json).

**S3:** tám câu trả lời cho ứng dụng LogiX-VN nằm trong [DESIGN.md](../../submission/s3/DESIGN.md), kèm [design.yaml](../../submission/s3/design.yaml), [gateway.yaml](../../submission/s3/manifests/gateway.yaml) và [classifier.yaml](../../submission/s3/manifests/classifier.yaml); đây là thiết kế chưa triển khai, chưa có bằng chứng bonus.

## 4. Quyết định kỹ thuật

Chuyển tiền xử lý lên GPU ở commit `bd6470f` giảm dữ liệu H2D 16 lần và cải thiện cả train lẫn infer, như phân tích trong [OPTIMISE.md](../../submission/s1/OPTIMISE.md). Chọn async và scale theo queue dựa trên số đo IO cùng mức giảm p95 chờ 205→1 s trong [FINDINGS.md](../../submission/s2/FINDINGS.md). Một con số dùng cho vấn đáp là `ceil(300/(114 × 0.7)) = 4` replica gateway trong [DESIGN.md](../../submission/s3/DESIGN.md): 300 là request/s, 114 là request/s/replica, 0.7 là mức sử dụng mục tiêu; nếu tải gấp đôi thì cần 8 replica và phải tăng giới hạn 6 trong manifest.

## 5. Khó khăn và cách xử lý

Các lỗi spawn/pickle và chia shard được sửa tại `974e5ef` bằng guard `__main__`, hàm cấp module và `crc32` trên toàn bộ mã kiện; kết quả kiểm tra và giải thích nằm trong [FINDINGS.md](../../submission/s2/FINDINGS.md). Train giảm 1132→997 img/s giữa các phiên/máy Colab cùng loại T4 dù code train giữ nguyên, nên cần đo lặp để tách ảnh hưởng môi trường, như nêu trong [OPTIMISE.md](../../submission/s1/OPTIMISE.md). S1 không dùng fixture, nhưng p95 chỉ đo `infer_step` và capacity batch 256 chưa chứng minh SLO trực tuyến; giới hạn này được nêu trong [DESIGN.md](../../submission/s3/DESIGN.md).

## 6. Tự đánh giá

[Kết quả tự chấm đã lưu](../../results/score_public.json) ghi **65/67 điểm script ước tính**, mục train đạt 2/4 và S3 đạt 19/19 kiểm tra nhất quán; 33 điểm TA và vấn đáp chưa chấm, còn ngưỡng GPU vẫn tạm thời theo [RUBRIC.md](../../RUBRIC.md).

**Claude:** viết và sửa [pipeline.py](../../lab/s1/pipeline.py) cùng [code S2](../../lab/s2/), chạy các lệnh đo S2 và thực hiện commit. Claude cũng tính sizing, viết [design.yaml](../../submission/s3/design.yaml) và [manifest](../../submission/s3/manifests/), tạo khung các file và giải thích khái niệm.

**Codex (OpenAI):** viết các đoạn diễn giải trong [OPTIMISE.md](../../submission/s1/OPTIMISE.md), [FINDINGS.md](../../submission/s2/FINDINGS.md), [DESIGN.md](../../submission/s3/DESIGN.md), [STACK.md](../../submission/s1/STACK.md), viết và rút gọn báo cáo cá nhân này; đồng thời đối chiếu code, số liệu và tài liệu nguồn, phân biệt số đo benchmark, kết quả mô phỏng với giả định thiết kế.

## 7. Tài liệu tham khảo

Code nền, benchmark và quy định lấy từ [repo đề bài VinUni-AI20k](https://github.com/VinUni-AI20k/K5-L3L4-Track2-Day17-GPU-Platform), còn dữ liệu lab là [CIFAR-10](https://cave.cs.toronto.edu/kriz/cifar.html) qua [prepare_data.py](../../lab/s1/prepare_data.py). Các phần giải thích tham khảo [CUDA Compatibility](https://docs.nvidia.com/deploy/cuda-compatibility/latest/index.html), [Turing Compatibility](https://docs.nvidia.com/cuda/turing-compatibility-guide/) và [Turing Tuning Guide](https://docs.nvidia.com/cuda/turing-tuning-guide/index.html) cho S1; [NVIDIA GPU sharing](https://docs.nvidia.com/datacenter/cloud-native/gpu-operator/latest/gpu-sharing.html) và [Kueue ClusterQueue](https://kueue.sigs.k8s.io/docs/concepts/cluster_queue/) cho phương án chia sẻ GPU ở S3.
