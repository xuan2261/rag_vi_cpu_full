# Phase 06: GPU Setup (Optional)

## Context Links
- Parent: [plan.md](plan.md)
- Previous: [Phase 05](phase-05-run-verify.md)
- Docs: [INSTALLATION.md](../../docs/INSTALLATION.md#11-gpu-setup-nvidia-cuda)

## Overview

| Field | Value |
|-------|-------|
| Date | 2026-01-10 |
| Priority | P3 - Optional |
| Effort | 30 min |
| Implementation Status | ⬜ Pending |
| Review Status | ⬜ Pending |

Cấu hình NVIDIA GPU để tăng tốc LLM inference ~5-10x.

## Requirements

- NVIDIA GPU với CUDA Compute Capability 6.1+
- VRAM 4GB+ (8GB+ recommended)
- NVIDIA Driver 450.80+
- CUDA Toolkit 11.7+
- cuDNN 8.6+

## Implementation Steps

### Step 1: Verify GPU

```bash
nvidia-smi
```

**Expected output:**
```
+-----------------------------------------------------------------------------+
| NVIDIA-SMI 535.x.x   Driver Version: 535.x.x   CUDA Version: 12.x         |
| GPU  Name        ...  Memory-Usage ...                                     |
+-----------------------------------------------------------------------------+
```

### Step 2: Install CUDA Toolkit

**Windows:**
1. Download from [NVIDIA CUDA Downloads](https://developer.nvidia.com/cuda-downloads)
2. Run installer → Custom → Select CUDA Runtime, Development, cuBLAS
3. Verify: `nvcc --version`

**Linux (Ubuntu):**
```bash
wget https://developer.download.nvidia.com/compute/cuda/repos/ubuntu2204/x86_64/cuda-keyring_1.1-1_all.deb
sudo dpkg -i cuda-keyring_1.1-1_all.deb
sudo apt-get update
sudo apt-get install cuda-toolkit-12-2

# Add to ~/.bashrc
export PATH=/usr/local/cuda-12.2/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/cuda-12.2/lib64:$LD_LIBRARY_PATH
source ~/.bashrc
```

### Step 3: Install cuDNN

**Windows:**
1. Download from [NVIDIA cuDNN](https://developer.nvidia.com/cudnn)
2. Extract and copy to CUDA directory:
```powershell
copy cudnn-*\bin\*.dll "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin"
copy cudnn-*\include\*.h "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\include"
copy cudnn-*\lib\x64\*.lib "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\lib\x64"
```

**Linux:**
```bash
sudo apt-get install libcudnn8 libcudnn8-dev
```

### Step 4: Reinstall llama-cpp-python with CUDA

```bash
# Uninstall existing
pip uninstall llama-cpp-python -y

# Windows PowerShell
$env:CMAKE_ARGS="-DGGML_CUDA=on"
pip install llama-cpp-python --no-cache-dir --force-reinstall

# Linux
CMAKE_ARGS="-DGGML_CUDA=on" pip install llama-cpp-python --no-cache-dir --force-reinstall
```

### Step 5: Update .env

```env
# GPU Configuration
N_GPU_LAYERS=99    # Offload ALL layers to GPU
CTX_LEN=16384      # Can increase with GPU
```

### Step 6: Verify GPU Offload

```python
# test_gpu.py
from llama_cpp import Llama

llm = Llama(
    model_path="models/model/qwen2.5-3b-instruct.Q4_K_M.gguf",
    n_gpu_layers=99,
    n_ctx=4096,
    verbose=True
)

# Look for: "offloaded X/Y layers to GPU"
```

### Step 7: Restart Server

```bash
python index_and_run.py
```

**Expected log:**
```
llm_load_tensors: offloaded 32/32 layers to GPU
llm_load_tensors: VRAM used: 2048.00 MB
```

## VRAM Requirements

| Model | Quantization | VRAM |
|-------|--------------|------|
| Qwen 2.5 3B | Q4_K_M | ~2.5 GB |
| Vistral 7B | Q4_K_M | ~5 GB |
| Llama 3.1 8B | Q4_K_M | ~6 GB |

## Todo List

- [ ] Verify GPU with nvidia-smi
- [ ] Install CUDA Toolkit
- [ ] Install cuDNN
- [ ] Reinstall llama-cpp-python with CUDA
- [ ] Update N_GPU_LAYERS in .env
- [ ] Verify GPU offload in logs

## Success Criteria

- [ ] `nvcc --version` shows CUDA version
- [ ] Server logs show "offloaded X/Y layers to GPU"
- [ ] Response time significantly faster (~5-10x)

## Troubleshooting

| Issue | Solution |
|-------|----------|
| CUDA not found | Check PATH includes CUDA bin |
| CUDA out of memory | Reduce N_GPU_LAYERS or CTX_LEN |
| cuBLAS not found | `sudo apt-get install libcublas-12-2` |
| Build fails | Install cmake: `pip install cmake` |

## Next Steps

→ [Phase 07: Advanced RAG](phase-07-advanced-rag.md)
