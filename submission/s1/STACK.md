# S1 · Stack từ phần cứng đến framework

Nguồn: [results/env.json](../../results/env.json) (Colab)

```
Tesla T4 · compute capability 7.5 (sm_75) · 15 GB
        ↓
NVIDIA driver 580.82.07        (hỗ trợ CUDA tối đa 13.0)
        ↓
CUDA runtime 13.0              (đi kèm wheel torch +cu130)
        ↓
cuDNN 92800
        ↓
PyTorch 2.14.1+cu130 · Python 3.13 · Linux 6.6 · 2 vCPU
```

## Câu 1 · Wheel PyTorch build cho CUDA mới hơn mức driver hỗ trợ sẽ báo lỗi gì, lỗi đó nằm ở tầng nào?

Trong ví dụ giả định wheel `cu140` yêu cầu driver mới hơn khả năng của driver hiện tại và không có cơ chế tương thích phù hợp, CUDA sẽ khởi tạo thất bại: `torch.cuda.is_available()` thường trả `False`, kèm cảnh báo “The NVIDIA driver on your system is too old”, còn thao tác CUDA có thể báo “CUDA driver version is insufficient for CUDA runtime version”. Lỗi nằm ở giao diện giữa CUDA runtime đi kèm wheel và NVIDIA driver; cần nâng driver hoặc chọn wheel tương thích.

## Câu 2 · Một image chỉ build cho `sm_90` chạy trên GPU của mình sẽ ra sao?

T4 có compute capability 7.5 (`sm_75`), còn `sm_90` thuộc Hopper, nên binary chỉ chứa kernel `sm_90` và không có PTX phù hợp sẽ không chạy được kernel trên T4. Container và thư viện vẫn có thể import thành công, nhưng khi launch kernel đầu tiên sẽ báo “no kernel image is available for execution on the device”; cần build có `sm_75`.
