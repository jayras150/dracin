# Image dracin untuk Vast.ai: ComfyUI + Wan2.2 TI2V-5B GGUF Q8_0 + FFmpeg
#
# Build lokal:
#   docker build -t dracin:local .
#   docker build --build-arg BAKE_MODEL=false -t dracin:code .   # tanpa model

FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime

ARG BAKE_MODEL=true
ARG COMFY_REPO=https://github.com/comfyanonymous/ComfyUI
ARG GGUF_NODE_REPO=https://github.com/city96/ComfyUI-GGUF
ARG COMFY_DIR=/opt/ComfyUI

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HUB_ENABLE_HF_TRANSFER=1 \
    COMFY_DIR=${COMFY_DIR} \
    BAKE_MODEL=${BAKE_MODEL}

# 1. FFmpeg + git
RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg git ca-certificates \
 && rm -rf /var/lib/apt/lists/*

# 2. ComfyUI + node ComfyUI-GGUF, tanpa .git
RUN git clone --depth 1 "${COMFY_REPO}" "${COMFY_DIR}" \
 && git clone --depth 1 "${GGUF_NODE_REPO}" "${COMFY_DIR}/custom_nodes/ComfyUI-GGUF" \
 && rm -rf "${COMFY_DIR}/.git" "${COMFY_DIR}/custom_nodes/ComfyUI-GGUF/.git"

# 3. torchvision dari index CUDA lebih dulu. Kalau dibiarkan, requirements ComfyUI
#    akan menarik torchvision dari PyPI (build CPU) dan bisa menurunkan torch CUDA.
RUN pip install --index-url https://download.pytorch.org/whl/cu124 torchvision

# 4. Dependency ComfyUI. torch sudah ada di base image; baris torch disaring
#    supaya pip tidak menyentuhnya.
COPY docker/prepare_comfy_requirements.py /tmp/prepare_comfy_requirements.py
RUN python /tmp/prepare_comfy_requirements.py "${COMFY_DIR}/requirements.txt" /tmp/comfy-req.txt \
 && pip install -r /tmp/comfy-req.txt \
 && rm -f /tmp/comfy-req.txt \
 && pip install -r "${COMFY_DIR}/custom_nodes/ComfyUI-GGUF/requirements.txt"

# 5. Dependency aplikasi
RUN pip install jupyterlab ipywidgets python-dotenv boto3 huggingface_hub hf_transfer

# 6. Model (default dibake; ~12,6 GB sehingga muat di runner gratis).
#    Unduh lewat Python API, bukan CLI, agar tidak bergantung pada entry point `hf`.
#    Cache HF dihapus di layer yang sama supaya tidak menumpuk.
COPY docker/download_models.py /tmp/download_models.py
RUN mkdir -p "${COMFY_DIR}/models/unet" "${COMFY_DIR}/models/text_encoders" "${COMFY_DIR}/models/vae" \
 && if [ "${BAKE_MODEL}" = "true" ]; then \
      python /tmp/download_models.py \
      && rm -rf /root/.cache/huggingface; \
    fi

# 7. Kode aplikasi
WORKDIR /workspace/dracin
COPY . /workspace/dracin

# 8. Cek saat build: modul wajib, model (kalau dibake), dan torch tetap CUDA
COPY docker/verify_modules.py /tmp/verify_modules.py
COPY docker/verify_models.py /tmp/verify_models.py
RUN python /tmp/verify_modules.py \
 && python /tmp/verify_models.py \
 && python -c "import torch; assert torch.version.cuda, 'torch bukan build CUDA'; print('torch', torch.__version__, 'cuda', torch.version.cuda)"

EXPOSE 8188 8888

# Vast.ai biasanya memasang server sendiri; ini default agar container tetap berguna
CMD ["bash", "-lc", "python /opt/ComfyUI/main.py --listen 0.0.0.0 --port 8188 & jupyter lab --ip=0.0.0.0 --port=8888 --no-browser --allow-root --ServerApp.token= --ServerApp.password= --ServerApp.root_dir=/workspace/dracin"]
