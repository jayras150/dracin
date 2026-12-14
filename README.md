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
| GPU | untuk Wan2.2 (inference video) |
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

# Wan2.2 video
WAN_REPO=/workspace/Wan2.2
WAN_CKPT_DIR=/workspace/Wan2.2-TI2V-5B
WAN_SIZE=1280*704
WAN_PYTHON=python
# Index CUDA untuk install torch: cu124, cu126, cu128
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

## 3. Menjalankan lewat notebook (cara utama)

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

## 4. Menggunakan UI di notebook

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

- `Wan2.2 repo` dan `ckpt_dir` sudah terisi dari `.env`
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

## 5. Menjalankan lewat CLI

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

## 6. Pemakaian sebagai library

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
    wan_repo=wan["wan_repo"],
    ckpt_dir=wan["ckpt_dir"],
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
clips = generate_episode_clips(manifest, "/workspace/Wan2.2", "/workspace/Wan2.2-TI2V-5B")
episode = assemble_episode(clips, "outputs/episode_001.mp4")
episode = add_subtitles(episode, script)
record_video_output("story_state.json", state, 1, episode)
```

---

## 7. Struktur file

### Kode pipeline

| File | Isi |
|---|---|
| `dracin_pipeline.ipynb` | **notebook utama, seluruh UI ipywidgets ada di sini** |
| `settings.py` | pembaca `.env` |
| `dracin_pipeline.py` | payload builder, pemanggil LLM, validasi, state |
| `autopilot.py` | loop cerita dan loop video |
| `setup_pipeline.py` | cek environment, clone, install, download model |
| `video_pipeline.py` | shot manifest, runner Wan2.2, FFmpeg |
| `subtitle_pipeline.py` | ASS dari dialog beat, burn ke video |
| `storage.py` | upload hasil video ke S3-compatible |
| `test_vastai_episode.py` | uji 1 episode end-to-end lewat CLI |

### Data dan hasil

| File | Isi |
|---|---|
| `story_config.json` | data cerita, karakter, `character_visual_lock` |
| `story_state.json` | memori lintas episode, script, path video |
| `assets/characters/` | gambar referensi karakter |
| `outputs/` | clip dan episode MP4 + ASS |
| `.env` | kredensial (tidak di-commit) |

---

## 8. Struktur `story_state.json`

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

## 9. Aturan yang ditegakkan otomatis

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

## 10. Penyimpanan S3 (opsional)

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

## 11. Pemecahan masalah

### `.env belum lengkap: endpoint_url, model, api_key`

Isi ketiga nilai itu di `.env`, atau set sebagai environment variable.

### `Repo atau checkpoint belum siap`

Jalankan tombol `Setup lengkap`, atau set `WAN_REPO` dan `WAN_CKPT_DIR` di `.env` ke lokasi yang benar.

### `generate.py tidak ditemukan`

`WAN_REPO` harus menunjuk folder hasil clone repo Wan2.2 yang berisi `generate.py`.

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

### `Failed to build 'flash_attn'` / `No module named 'torch'`

Ini terjadi kalau `pip install -r requirements.txt` dijalankan apa adanya: `flash_attn` dibangun dari source dan butuh `torch` yang belum terpasang.

Pipeline sekarang menangani ini otomatis:

1. `torch` dan `torchvision` dipasang lebih dulu dari index CUDA (`CUDA_VERSION` di `.env`).
2. `flash_attn`, `xformers`, `bitsandbytes`, dan `apex` disaring dari requirements dan tidak dipaksa dipasang.
3. `flash_attn` dicoba terpisah dengan `--no-build-isolation`; kalau gagal, setup tetap lanjut karena Wan2.2 bisa jalan tanpa itu.

Kalau masih gagal, sesuaikan `CUDA_VERSION` dengan driver GPU Anda (`cu124`, `cu126`, `cu128`).

### `dependency belum lengkap: ...`

Modul wajib (`torch`, `diffusers`, `transformers`, `einops`, `ftfy`) belum bisa diimpor. Jalankan ulang cell Setup, lalu periksa pesan errornya.

### `S3 gagal: ...` / upload tidak jalan

Pastikan `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, dan `S3_SECRET_KEY` terisi di `.env`. Tekan `Cek S3` di UI untuk memverifikasi akses bucket. Kalau upload gagal, video lokal tetap tersimpan.

### `durasi episode X tidak sesuai total clip Y`

Ada clip yang hilang atau korup. Hapus folder `outputs` untuk episode itu lalu generate ulang.

---

## 12. Catatan produksi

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
