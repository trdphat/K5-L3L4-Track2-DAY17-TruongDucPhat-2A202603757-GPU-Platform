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

<!-- TỰ VIẾT: ví dụ wheel cu140 trên driver chỉ hỗ trợ CUDA 13.0 → torch.cuda.is_available() ra sao, thông báo lỗi kiểu gì ("driver too old" / "CUDA driver version is insufficient")? Tầng nào không tương thích: driver hay runtime? -->

## Câu 2 · Một image chỉ build cho `sm_90` chạy trên GPU của mình sẽ ra sao?

<!-- TỰ VIẾT: T4 là sm_75, sm_90 là Hopper (H100). Binary chỉ có kernel sm_90, không có PTX để JIT → khi chạy kernel đầu tiên báo lỗi gì ("no kernel image is available for execution on the device")? Import được nhưng chạy thì sao? -->
