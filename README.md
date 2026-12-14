# Dracin Autopilot

Pipeline pembuat serial drama pendek (dracin) 100+ episode di JupyterLab / Vast.ai.

Alur lengkap:

```
story_config.json  ->  LLM pembuat alur  ->  episode script  ->  Wan2.2 video  ->  FFmpeg  ->  episode MP4 + subtitle
```

---

## 1. Prasyarat

| Kebutuhan | Keterangan |
|---|---|
| Python | 3.10+ |
| `ipywidgets` | UI tombol di JupyterLab |
| `python-dotenv` | opsional (ada fallback parser manual) |
| FFmpeg + ffprobe | wajib, harus ada di `PATH` |
| GPU | untuk Wan2.2 lewat ComfyUI |
| Endpoint LLM | OpenAI-compatible (`/chat/completions`) |

Cek cepat:

```bash
ffmpeg -version
ffprobe -version
python -c "import ipywidgets; print(ipywidgets.__version__)"
```

Install dependency Python:

```python
%pip install ipywidgets python-dotenv
```

---

## 2. Konfigurasi `.env`

Salin template lalu isi:

```bash
cp .env.example .env
```

Isi `.env`:

```bash
# LLM pembuat alur cerita
LLM_ENDPOINT=http://localhost:8000/v1
LLM_MODEL=nama-model
LLM_API_KEY=isi-api-key-anda
LLM_TEMPERATURE=0.7
LLM_MAX_TOKENS=4096
LLM_TIMEOUT=120

# Wan2.2 video (ComfyUI + GGUF)
COMFY_URL=http://127.0.0.1:8188
COMFY_DIR=/opt/ComfyUI
WAN_UNET=Wan2.2-TI2V-5B-Q8_0.gguf
WAN_CLIP=umt5_xxl_fp8_e4m3fn_scaled.safetensors
WAN_VAE=wan2.2_vae.safetensors
WAN_USE_GGUF=true
WAN_WIDTH=1280
WAN_HEIGHT=704
WAN_FPS=24
CUDA_VERSION=cu124

# Batas biaya per run
LLM_MAX_CALLS=200

# Opsional, hanya untuk download model dari Hugging Face
HF_TOKEN=

# S3-compatible storage (opsional, untuk simpan hasil video)
S3_ENDPOINT=https://s3.amazonaws.com
S3_BUCKET=nama-bucket
S3_ACCESS_KEY=
S3_SECRET_KEY=
S3_REGION=
S3_PREFIX=dracin
S3_PUBLIC_BASE_URL=
```

Catatan:

- `.env` sudah ada di `.gitignore`, jangan di-commit.
- Environment variable yang sudah diset **menang** atas `.env`, jadi bisa ditimpa sementara:

  ```bash
  LLM_MODEL=model-lain python test_vastai_episode.py
  ```

- Untuk menunjuk `.env` di lokasi lain:

  ```bash
  DRACIN_ENV_FILE=/workspace/.env python test_vastai_episode.py
  ```

- Kredensial **tidak pernah** masuk ke payload cerita, `story_config.json`, atau `story_state.json`.
- Upload S3 aktif hanya jika `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, dan `S3_SECRET_KEY` terisi. Kosongkan salah satunya untuk menonaktifkan.

---

## 3. Menjalankan dengan satu perintah (cara utama)

```bash
dracin
```

Satu perintah ini menjalankan semuanya:

1. Membuat `.env` dari `.env.example` kalau belum ada
2. Menjalankan ComfyUI di background (port 8188) dan menunggu sampai siap
3. Menjalankan UI Gradio (port 7860)
4. Menampilkan URL yang bisa dibuka dari browser Anda

Contoh keluaran:

```text
[dracin] .env ditemukan: /workspace/dracin/.env
[dracin] ComfyUI dijalankan (pid 1234), menunggu siap...
[dracin] ComfyUI siap di http://127.0.0.1:8188
[dracin] UI akan tersedia di: http://<ip-instance>:7860
[dracin] tekan Ctrl+C untuk berhenti
```

Buka URL itu di browser, seluruh pipeline siap dipakai lewat tombol.

### Opsi

```bash
dracin --port 7860          # ganti port UI
dracin --comfy-port 8188    # ganti port ComfyUI
dracin --no-comfy           # ComfyUI sudah jalan sendiri
dracin --setup              # setup ComfyUI + model dulu, lalu jalankan
dracin --share              # pakai link publik Gradio
```

Di dalam image Docker, perintah `dracin` sudah tersedia di `PATH`. Di luar image:

```bash
./dracin
# atau
python cli.py
```

### Panel UI

| Tab | Isi |
|---|---|
| Setup | Cek environment, Cek ComfyUI, Cek S3, Setup lengkap |
| Kredensial | Upload `.env` dari komputer lokal, baca, muat |
| Cerita | Form cerita, karakter JSON, simpan config, generate alur |
| Video | URL ComfyUI, nama model, generate clip, gabung, upload S3 |

Setiap tombol menampilkan status hasil dan menulis log ber-timestamp di panel kanan.

### Upload `.env` dari komputer lokal

Di tab **Kredensial**:

1. Klik kotak **File .env** dan pilih file dari komputer Anda
2. Klik **Upload dan pasang .env**
3. File ditulis ke instance, `.env` lama dicadangkan sebagai `.env.bak`
4. Klik **Muat kredensial** untuk memakainya tanpa restart

Tombol **Baca .env** menampilkan isinya, tapi nilai yang mengandung `KEY`, `SECRET`, `TOKEN`, atau `PAT` disamarkan.

### Editor nano

Image sudah menyertakan `nano` kalau Anda lebih suka mengedit langsung:

```bash
nano /workspace/dracin/.env
```

---

## 4. Menjalankan lewat notebook (alternatif)

Buka `dracin_pipeline.ipynb` di JupyterLab, lalu jalankan cell dari atas ke bawah.

**Seluruh UI dibangun langsung di dalam notebook dengan `ipywidgets`.** Tidak ada file UI lain yang perlu dibuka.

| Cell | Isi |
|---|---|
| 0 | install dependency |
| 1 | cek environment |
| 2 | setup Wan2.2 (clone + install + download model) |
| 3a | UI — helper dan panel cerita |
| 3b | UI — panel video, tombol, dan tampilan |
| 4 | generate cerita tanpa UI |
| 5 | generate video tanpa UI |
| 6 | satu episode saja |
| 7 | menonton hasil video |
| 8 | diagnosa |

Cell 2 hanya perlu dijalankan sekali. Cell 4 sampai 6 opsional, kalau ingin lewat library tanpa UI.

---

## 5. Menggunakan UI di notebook

Setelah cell 3a dan 3b dijalankan, UI muncul dengan tiga bagian:

```
[Setup]         Cek environment | Setup lengkap
[Panel cerita]  form cerita + karakter + upload gambar + tombol generate
[Panel video]   path Wan2.2 + generate clip + gabung episode + subtitle
[Status]        status singkat dan log
```

### Langkah 1 — Setup environment

Klik:

```
Cek environment
```

Akan tampil status GPU, FFmpeg, repo Wan2.2, dan checkpoint.

Lalu klik:

```
Setup lengkap (clone + install + model)
```

Tombol ini menjalankan berurutan:

1. `git clone https://github.com/Wan-Video/Wan2.2`
2. `pip install -r requirements.txt`
3. Download `Wan-AI/Wan2.2-TI2V-5B` via `huggingface_hub`
4. Deteksi path otomatis

Proses ini lama (unduhan beberapa GB). Kalau repo dan model sudah ada, langkah yang sudah selesai akan dilewati.

### Langkah 2 — Isi cerita

Di panel cerita, isi:

- Bahasa
- Sinopsis / alur cerita
- Genre
- Tema
- Tone
- Target jumlah episode

Tambahkan karakter dengan tombol `+ Karakter utama` dan `+ Karakter pendukung`. Setiap karakter punya:

- Nama
- ID
- Peran
- Sifat
- Tujuan
- **Visual lock** — deskripsi visual yang wajib dipertahankan persis
- **Upload gambar** — opsional, referensi visual karakter

### Langkah 3 — Simpan dan muat kredensial

Klik:

```
1. Simpan config
```

menghasilkan `story_config.json`.

Lalu klik:

```
Muat kredensial dari .env
```

Status akan menampilkan model dan endpoint yang terbaca.

### Langkah 4 — Generate cerita

Dua pilihan:

**Manual, satu batch per klik:**

```
2. Buat payload   ->  3. Jalankan AI   ->  4. Update state
```

**Otomatis sampai target episode:**

```
Otomatis sampai target episode
```

Mode otomatis melakukan loop:

```
arc 1: episode 1-10
  tulis episode 1-3
  tulis episode 4-6
  tulis episode 7-9
  tulis episode 10-10
arc 2: episode 11-20
  ...
```

Berhenti otomatis saat `episode_cursor` melewati target, atau saat menyentuh `Batas panggilan LLM`.

Setelah selesai, status menampilkan laporan:

```
Serial selesai. Cursor: 101 | 34/200 panggilan (selesai)
```

### Langkah 5 — Generate video

Di panel video:

- `ComfyUI URL` dan nama file model sudah terisi dari `.env`
- `Bakar subtitle` aktif secara default

Klik:

```
Generate semua episode
```

Untuk setiap episode, pipeline menjalankan:

1. Beat -> shot prompt (menyisipkan `character_visual_lock`)
2. Wan2.2 generate clip per shot
3. FFmpeg normalisasi + concat
4. Bakar subtitle
5. Catat ke `story_state.json`

Episode yang sudah punya video akan dilewati, jadi aman dijalankan ulang.

Hasil:

```
outputs/episode_001_sub.mp4
outputs/episode_001_sub.ass
```

---

## 6. Menjalankan lewat CLI

### Uji satu episode end-to-end di Vast.ai

```bash
python test_vastai_episode.py --episodes 1
```

Skrip ini memeriksa environment, menulis episode, generate clip Wan, gabung, bakar subtitle, lalu melaporkan ukuran file dan total waktu.

Pakai script episode yang sudah ada (lewati tahap cerita):

```bash
python test_vastai_episode.py --skip-story
```

### Self-check

```bash
python test_dracin_pipeline.py
python test_video_pipeline.py
python test_subtitle_pipeline.py
```

### Pengisian config interaktif (tanpa UI)

```bash
python dracin_pipeline.py
```

---

## 7. Pemakaian sebagai library

### Cerita otomatis

```python
from autopilot import run_story_serial
from settings import llm_config

state = run_story_serial(
    llm_config=llm_config(),
    target_episodes=100,
    max_calls=200,
    on_progress=print,
)
```

### Video otomatis

```python
from autopilot import run_video_serial
from settings import wan_config

wan = wan_config()
results = run_video_serial(
    comfy_url=wan["comfy_url"],
    size=wan["size"],
    episodes=[1, 2, 3],
    subtitles=True,
    on_progress=print,
)
```

### Satu episode saja

```python
from dracin_pipeline import episodes_to_shots, load_json, record_video_output
from video_pipeline import assemble_episode, build_shot_manifest, generate_episode_clips
from subtitle_pipeline import add_subtitles

config = load_json("story_config.json")
state = load_json("story_state.json")
script = state["episode_scripts"]["1"]

manifest = build_shot_manifest({"episode": 1, "shots": episodes_to_shots(script, config)}, "outputs")
clips = generate_episode_clips(
    manifest, wan["comfy_url"], wan["width"], wan["height"], wan["fps"],
    unet_name=wan["unet_name"], clip_name=wan["clip_name"], vae_name=wan["vae_name"],
)
episode = assemble_episode(clips, "outputs/episode_001.mp4")
episode = add_subtitles(episode, script)
record_video_output("story_state.json", state, 1, episode)
```

---

## 8. Struktur file

### Kode pipeline

| File | Isi |
|---|---|
| `dracin_pipeline.ipynb` | **notebook utama, seluruh UI ipywidgets ada di sini** |
| `settings.py` | pembaca `.env` |
| `dracin_pipeline.py` | payload builder, pemanggil LLM, validasi, state |
| `autopilot.py` | loop cerita dan loop video |
| `setup_pipeline.py` | cek environment, clone ComfyUI, install, download model |
| `comfy_workflow.py` | workflow API-format ComfyUI untuk Wan2.2 GGUF |
| `comfy_client.py` | client ComfyUI: upload, queue, tunggu, ambil video |
| `video_pipeline.py` | shot manifest, runner ComfyUI, FFmpeg |
| `subtitle_pipeline.py` | ASS dari dialog beat, burn ke video |
| `storage.py` | upload hasil video ke S3-compatible |
| `cli.py` | entry point perintah `dracin` |
| `app_gradio.py` | UI Gradio dengan status tiap tombol |
| `ui_server.py` | deteksi URL publik dan jalankan Gradio |
| `test_vastai_episode.py` | uji 1 episode end-to-end lewat CLI |
| `Dockerfile` | image untuk Vast.ai |
| `docker/` | skrip bantu saat build image |
| `.github/workflows/docker-build.yml` | build dan push image |

### Data dan hasil

| File | Isi |
|---|---|
| `story_config.json` | data cerita, karakter, `character_visual_lock` |
| `story_state.json` | memori lintas episode, script, path video |
| `assets/characters/` | gambar referensi karakter |
| `outputs/` | clip dan episode MP4 + ASS |
| `.env` | kredensial (tidak di-commit) |

---

## 9. Struktur `story_state.json`

```json
{
  "schema_version": "1.1",
  "episode_cursor": 4,
  "current_arc": 1,
  "timeline": [],
  "character_status": {},
  "reveals_completed": [],
  "arc_summaries": [],
  "locations": {},
  "items": {},
  "episode_scripts": {},
  "video_outputs": {},
  "video_urls": {},
  "last_continuity_notes": [],
  "last_run_report": {
    "reason": "selesai",
    "calls": 2,
    "max_calls": 200,
    "log": []
  }
}
```

Kunci penting:

- `episode_cursor` — episode berikutnya yang akan ditulis
- `episode_scripts` — naskah per episode, sumber prompt video
- `video_outputs` — path MP4 per episode
- `video_urls` — URL S3 per episode (kalau upload aktif)
- `last_run_report` — laporan biaya panggilan LLM

---

## 10. Aturan yang ditegakkan otomatis

### Batas chunking

- `arc_outline`: 10-20 episode per panggilan
- `episodes_batch`: 1-3 episode per panggilan

### Gate episode

Setiap episode divalidasi sebelum disimpan:

- 3-5 beat
- setiap beat punya `summary`/`action`/`prompt`
- setiap beat punya `dialogue` (kalau tidak, subtitle kosong)
- setiap beat punya `duration` angka > 0
- total durasi 120-180 detik

Episode yang gagal validasi **ditolak** dan tidak masuk state.

### Kontinuitas

- `character_visual_lock` disuntikkan ke prompt video
- `episode_cursor` menjaga urutan
- `arc_summaries` dikirim ke panggilan berikutnya
- perubahan state dicatat via `continuity_notes`

### Video

- `frame_num` wajib `4n+1` (17/33/49/81/121)
- clip tanpa audio diberi silent track
- concat memakai re-encode, bukan `-c copy`
- durasi episode dicek terhadap total clip
- file korup ditolak `ffprobe`
- semua proses FFmpeg punya timeout

### Subtitle

- gaya: putih, bold, outline gelap 3.2, shadow 1.6
- posisi: bawah tengah, di dalam frame
- override code ASS berbahaya dinetralkan

### Ketahanan

- respons LLM berfence markdown otomatis dibersihkan
- checkpoint clip: clip valid dilewati
- retry per shot dengan backoff
- batas `LLM_MAX_CALLS` menghentikan run sendiri

---

## 11. Model video: Wan2.2 TI2V-5B GGUF

Model video memakai GGUF dari `QuantStack/Wan2.2-TI2V-5B-GGUF` (kuantisasi Q8_0).

### Kenapa GGUF

| Aspek | Model penuh | GGUF Q8_0 |
|---|---|---|
| DiT | 18,6 GB (3 shard safetensors) | 5,03 GB (satu file) |
| Total dengan encoder + VAE | 31,9 GB | 12,6 GB |
| Muat di Docker runner gratis | tidak | ya |
| VRAM | lebih besar | lebih hemat |
| Backend | `generate.py` repo Wan-Video | ComfyUI + node ComfyUI-GGUF |

### Tiga file yang dibutuhkan

| File | Ukuran | Folder ComfyUI |
|---|---|---|
| `Wan2.2-TI2V-5B-Q8_0.gguf` | 5,03 GB | `models/unet/` |
| `umt5_xxl_fp8_e4m3fn_scaled.safetensors` | 6,27 GB | `models/text_encoders/` |
| `wan2.2_vae.safetensors` | 1,31 GB | `models/vae/` |

### Batasan penting

GGUF **hanya berisi DiT**, bukan model lengkap. Text encoder dan VAE tetap perlu diunduh terpisah.

GGUF **tidak bisa dipakai** oleh `generate.py` resmi Wan-Video maupun diffusers:

- `WanTransformer3DModel` di diffusers tidak punya `from_single_file`
- `pipeline_wan.py` tidak mendukung GGUF
- README repo GGUF menyatakan hanya didukung node `ComfyUI-GGUF`

Karena itu pipeline video memakai ComfyUI sebagai backend.

### Menyesuaikan model

Semua nama file diatur lewat `.env`:

```bash
WAN_UNET=Wan2.2-TI2V-5B-Q8_0.gguf
WAN_CLIP=umt5_xxl_fp8_e4m3fn_scaled.safetensors
WAN_VAE=wan2.2_vae.safetensors
WAN_USE_GGUF=true
```

Ganti `WAN_UNET` untuk memakai kuantisasi lain, misal `Wan2.2-TI2V-5B-Q4_K_M.gguf` (3,20 GB) kalau VRAM terbatas.

Set `WAN_USE_GGUF=false` kalau memakai safetensors biasa dari Comfy-Org (`wan2.2_ti2v_5B_fp16.safetensors`, 9,31 GB) — node `UNETLoader` bawaan akan dipakai.

### Resolusi dan frame

- `width` dan `height` harus kelipatan 32 (model membulatkan ke bawah diam-diam kalau tidak)
- `frames` harus `4n+1`: 17, 33, 49, 81, 121
- default: 1280x704, 121 frame, 24 fps

---

## 12. Penyimpanan S3 (opsional)

Hasil video per episode bisa langsung diunggah ke S3-compatible storage begitu episode selesai digabung.

Isi `.env`:

```bash
S3_ENDPOINT=https://s3.amazonaws.com
S3_BUCKET=nama-bucket
S3_ACCESS_KEY=...
S3_SECRET_KEY=...
S3_REGION=
S3_PREFIX=dracin
S3_PUBLIC_BASE_URL=
```

Perilaku:

| Aspek | Keterangan |
|---|---|
| Aktivasi | aktif hanya jika `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` terisi |
| Struktur key | `<S3_PREFIX>/episode_001.mp4` |
| File pendamping | `.ass` ikut diunggah dengan `ContentType` benar |
| `ContentType` | `video/mp4` untuk MP4, `text/plain` untuk ASS |
| URL | dari `S3_PUBLIC_BASE_URL` bila diisi, kalau tidak `<endpoint>/<bucket>/<key>` |
| Pencatatan | URL disimpan di `story_state.json` pada `video_urls` |
| Kegagalan upload | video lokal tetap ada, pipeline lanjut, kegagalan dilaporkan di log |

Di UI notebook:

- Tombol `Cek S3` memverifikasi kredensial dan akses bucket.
- Toggle `Upload ke S3` mengatur apakah upload dijalankan (default mengikuti `.env`).

Pemakaian langsung:

```python
from settings import s3_config, s3_enabled
from storage import check_storage, upload_episode

if s3_enabled():
    print(check_storage(s3_config()))
    info = upload_episode("outputs/episode_001_sub.mp4", s3_config(), 1)
    print(info["url"])
```

Contoh untuk MinIO, Cloudflare R2, Backblaze B2, Wasabi, atau DigitalOcean Spaces:

```bash
S3_ENDPOINT=https://minio.example.com
S3_BUCKET=dracin
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=...
S3_PREFIX=series-pertama
```

---

## 13. Docker image (untuk Vast.ai)

Image dibangun di GitHub Actions lalu dipush ke Docker Hub, sehingga instance Vast.ai tidak perlu mengunduh dependency lagi.

### File terkait

| File | Isi |
|---|---|
| `Dockerfile` | base `pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime` |
| `.github/workflows/docker-build.yml` | build dan push otomatis |
| `.dockerignore` | mencegah `.env` dan artefak besar masuk image |
| `docker/prepare_comfy_requirements.py` | saring torch dari requirements ComfyUI |
| `docker/download_models.py` | unduh 3 file model saat build |
| `docker/verify_modules.py` | cek modul wajib saat build |
| `docker/verify_models.py` | cek file model saat build |

### Isi image

```text
pytorch 2.5.1 + CUDA 12.4 + cuDNN 9
FFmpeg, ffprobe, git
ComfyUI di /opt/ComfyUI
node ComfyUI-GGUF di /opt/ComfyUI/custom_nodes/ComfyUI-GGUF
model: DiT GGUF Q8_0 (5,03 GB) + text encoder fp8 (6,27 GB) + VAE (1,31 GB)
jupyterlab, ipywidgets, python-dotenv, boto3, huggingface_hub, hf_transfer
kode aplikasi di /workspace/dracin
```

Model **dibake secara default** karena totalnya hanya ±12,6 GB sehingga muat di runner gratis.

### Secret yang dibutuhkan

| Secret | Isi |
|---|---|
| `DOCKER_PAT` | Docker Hub access token (Read & Write) |

Username Docker Hub diatur di `env.DOCKER_USERNAME` pada workflow, bukan di secret karena bukan rahasia. Ubah nilainya kalau username Docker Hub berubah.

### Menjalankan build

Otomatis saat push ke `main` yang mengubah `Dockerfile`, `setup_pipeline.py`, atau workflow itu sendiri.

Manual: tab **Actions** -> **Build and push image** -> **Run workflow**.

### Tag yang dihasilkan

```text
sujinwo555/dracin:latest       <- dengan model GGUF (~20 GB)
sujinwo555/dracin:latest-code  <- tanpa model (~8-10 GB)
sujinwo555/dracin:<sha7>       <- versi per commit
```

### Model dibake atau tidak

| Mode | Ukuran | Build | Cara pakai |
|---|---|---|---|
| `bake_model=true` (default) | ~20 GB | ~40-70 menit | instance langsung siap |
| `bake_model=false` | ~8-10 GB | ~15-25 menit | model diunduh saat instance jalan |

Model GGUF Q8_0 dipilih karena totalnya ±12,6 GB, sehingga muat di runner GitHub gratis setelah pembersihan disk (workflow menghapus Android SDK, GHC, CodeQL, dotnet, Swift, boost, Edge, Chromium — total ±26 GB).

Kalau build tetap kehabisan disk, pakai `bake_model=false` lalu unduh model saat runtime.

### Pakai di Vast.ai

1. Set image ke `sujinwo555/dracin:latest`.
2. Set environment variable berikut di template Vast.ai:

```text
COMFY_DIR=/opt/ComfyUI
COMFY_URL=http://127.0.0.1:8188
```

3. Jalankan ComfyUI di dalam container:

```bash
python /opt/ComfyUI/main.py --listen 0.0.0.0 --port 8188
```

4. Isi `.env` di `/workspace/dracin/.env` (tidak ikut image, jadi harus dibuat di instance).

5. Tekan `Cek ComfyUI` di notebook untuk memastikan server dan node GGUF terbaca.

Kalau memakai `bake_model=false`, jalankan tombol `Setup lengkap ComfyUI + model` di notebook untuk mengunduh model sekali (tersimpan di volume instance).

### Build lokal

```bash
docker build -t dracin:local .
docker run --gpus all -p 8888:8888 -v "$PWD/.env:/workspace/dracin/.env" dracin:local
```

---

## 14. Pemecahan masalah

### `.env belum lengkap: endpoint_url, model, api_key`

Isi ketiga nilai itu di `.env`, atau set sebagai environment variable.

### `ComfyUI atau model belum siap`

Jalankan tombol `Setup lengkap ComfyUI + model`, atau set `COMFY_DIR` di `.env` ke lokasi ComfyUI yang benar.

### `node type UnetLoaderGGUF tidak dikenal`

Node `ComfyUI-GGUF` belum terpasang di `custom_nodes`. Jalankan `setup_comfy()`.

### `ffmpeg tidak ditemukan di PATH`

Install FFmpeg, lalu pastikan `ffmpeg` dan `ffprobe` bisa dipanggil dari terminal.

### `episode N total 90s, harus 120-180s`

LLM menghasilkan total durasi di luar rentang. Pipeline menolak episode itu. Jalankan ulang generate untuk episode tersebut.

### `beat N tanpa dialogue (subtitle akan kosong)`

LLM tidak mengisi dialog. Cek apakah model mengikuti `storytelling_skill` di payload. Model yang lebih kecil sering mengabaikan schema.

### `Wan shot N gagal setelah 3 percobaan`

Cek VRAM. Kalau kurang, biarkan `--offload_model True` dan `--t5_cpu` aktif (default). Kalau VRAM cukup, matikan lewat parameter `offload_model=False` di `generate_shot_clip`.

### Video tanpa subtitle

Pastikan `Bakar subtitle` aktif, dan pastikan beat punya field `dialogue`.

### Build Docker gagal: `no space left on device`

Runner GitHub gratis hanya punya ±14 GB. Mode `bake_model=true` butuh ±42 GB. Workflow sudah menghapus Android SDK, GHC, CodeQL, dotnet, Swift, boost, Edge, dan Chromium (±26 GB), tapi hasilnya tetap tipis.

Solusi: pakai mode default (tanpa `bake_model`), lalu unduh model saat instance Vast.ai jalan. Model tersimpan di volume sehingga hanya sekali unduh.

### `ComfyUI tidak bisa dihubungi`

Server ComfyUI belum jalan. Jalankan:

```bash
python /opt/ComfyUI/main.py --listen 0.0.0.0 --port 8188
```

Lalu tekan `Cek ComfyUI` di notebook.

### `ComfyUI menolak request` / `node type UnetLoaderGGUF tidak dikenal`

Node `ComfyUI-GGUF` belum terpasang. Jalankan `setup_comfy()` atau tombol `Setup lengkap ComfyUI + model`.

### `dependency belum lengkap: ...`

Modul wajib (`torch`, `gguf`, `diffusers`, `transformers`) belum bisa diimpor. Jalankan ulang setup, lalu periksa pesan errornya.

### `S3 gagal: ...` / upload tidak jalan

Pastikan `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, dan `S3_SECRET_KEY` terisi di `.env`. Tekan `Cek S3` di UI untuk memverifikasi akses bucket. Kalau upload gagal, video lokal tetap tersimpan.

### `durasi episode X tidak sesuai total clip Y`

Ada clip yang hilang atau korup. Hapus folder `outputs` untuk episode itu lalu generate ulang.

---

## 15. Catatan produksi

Sudah kuat:

- pemisahan kredensial dari payload
- validasi struktur dan durasi episode
- checkpoint dan retry video
- normalisasi media sebelum concat
- batas biaya per run

Belum diverifikasi:

- inference Wan2.2 nyata (butuh GPU dan checkpoint asli)
- kualitas naratif output model
- durasi video nyata vs durasi yang dilaporkan LLM

Subtitle dibakar permanen (hardcoded). Untuk subtitle yang bisa dinyalakan/matikan, perlu soft-sub (mux track terpisah), bukan burn.
