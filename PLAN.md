# Plan

## Tahap cerita (selesai)

- [x] Buat schema `story_config.json`.
- [x] Buat schema `story_state.json`.
- [x] Implementasikan `dracin_pipeline.py`.
- [x] Tambahkan self-check `test_dracin_pipeline.py`.
- [x] Tambahkan pengisian config interaktif.
- [x] Tambahkan storytelling skill otomatis ke payload.
- [x] Jadikan kredensial LLM sementara dan hanya dipakai saat generate.
- [x] Tambahkan upload gambar referensi karakter di UI.

## Tahap video (selesai)

- [x] `video_pipeline.py`: shot manifest, runner CLI Wan2.2, FFmpeg normalize/assemble.
- [x] UI panel video di dalam notebook.
- [x] Konversi beat LLM menjadi shot prompt (`episodes_to_shots`).
- [x] Simpan `episode_scripts` dan `video_outputs` ke `story_state.json`.

## Perbaikan bug hasil audit (selesai)

- [x] `save_json` menulis newline literal sehingga JSON rusak.
- [x] `add_main` tidak terdefinisi sehingga UI crash saat dibuat.
- [x] `collect()` crash karena `.strip()` pada `FileUpload`/`HTML`.
- [x] Mode `episodes_batch` memakai jumlah episode di luar batas.
- [x] Tombol `assemble` menimpa fungsi `assemble` di panel video.
- [x] `normalize_clip` tidak menangani clip tanpa audio.
- [x] `assemble_episode` memakai `-c copy` sehingga episode bisa terpotong tanpa error.
- [x] `ffprobe` belum memvalidasi stream video dan durasi.
- [x] FFmpeg/ffprobe tanpa timeout.
- [x] Adapter HTTP Wan diganti pemanggil CLI resmi repo Wan2.2.

## Setup & autopilot (selesai)

- [x] `setup_pipeline.py`: cek environment, clone repo, install deps, download model, deteksi path otomatis.
- [x] `autopilot.py`: loop cerita sampai target episode + loop video semua episode.
- [x] UI tunggal dengan tombol setup dan kedua panel.
- [x] Tombol "Otomatis sampai target episode" di panel cerita.
- [x] Tombol "Generate semua episode" di panel video.
- [x] Path repo/ckpt terisi otomatis.

## Subtitle (selesai)

- [x] `subtitle_pipeline.py`: bangun ASS dari dialog beat + burn ke video via libass.
- [x] Gaya subtitle: putih, bold, outline gelap 3.2, shadow, alignment bawah tengah.
- [x] Posisi bawah di dalam frame (MarginV dari tinggi video, teks di 92% tinggi frame).
- [x] Toggle "Bakar subtitle" di panel video.
- [x] Autopilot membakar subtitle otomatis tiap episode.
- [x] Skill cerita mewajibkan field `dialogue` per beat.

## Hardening produksi (selesai)

- [x] `strip_fence`: buang pagar markdown sebelum parse JSON.
- [x] `validate_episode`: gate 3-5 beat, dialogue wajib, duration > 0, total 120-180s.
- [x] Checkpoint clip per shot: clip valid dilewati, clip korup dibuat ulang.
- [x] Retry per shot dengan backoff (default 2 retry).
- [x] Batas biaya per run (`max_calls`) + laporan panggilan di `last_run_report`.
- [x] Validasi berlapis di autopilot sebelum menyimpan state.
- [x] `test_vastai_episode.py`: skrip uji 1 episode nyata di Vast.ai.

## Konfigurasi .env (selesai)

- [x] `settings.py`: baca `.env` (fallback environment), helper `llm_config`/`wan_config`/`max_calls`.
- [x] `.env.example` sebagai template; `.gitignore` mencegah `.env` ter-commit.
- [x] UI: field endpoint/model/API key manual dihapus, diganti tombol "Muat kredensial dari .env".
- [x] Panel video mengambil path repo/ckpt/size dari `.env`.
- [x] `test_vastai_episode.py` membaca `.env` (tidak lagi minta argumen endpoint/model).
- [x] `DRACIN_ENV_FILE` untuk menunjuk file `.env` di lokasi lain.

## Dokumentasi & UI notebook (selesai)

- [x] `README.md`: prasyarat, `.env`, notebook, UI, CLI, library, struktur file, pemecahan masalah.
- [x] `dracin_pipeline.ipynb`: seluruh UI ipywidgets dibangun di dalam notebook.
- [x] Hapus file UI terpisah (`main_ui.py`, `dracin_ui.py`, `video_ui.py`) agar satu sumber kebenaran.
- [x] Hapus `jupyter_pipeline_example.py` (digantikan notebook).

## Penyimpanan S3 (selesai)

- [x] `storage.py`: upload MP4 + ASS ke S3-compatible via boto3.
- [x] `settings.py`: `s3_config` dan `s3_enabled` dari `.env`.
- [x] `.env.example`: kredensial S3 (endpoint, bucket, key, region, prefix, public base URL).
- [x] `autopilot.run_video_serial`: upload otomatis per episode, URL dicatat di `video_urls`.
- [x] UI notebook: tombol `Cek S3` dan toggle `Upload ke S3`.
- [x] Kegagalan upload tidak menghentikan pipeline.

## Perbaikan setup dependency (selesai)

- [x] `filter_requirements`: saring paket yang butuh torch saat build (`flash_attn`, `xformers`, `bitsandbytes`, `apex`, `deepspeed`) dan paket torch itu sendiri.
- [x] `install_torch`: pasang torch + torchvision dari index CUDA (`CUDA_VERSION` di `.env`).
- [x] `install_flash_attn`: coba terpisah dengan `--no-build-isolation`; gagal tidak fatal.
- [x] `setup_all`: urutan clone -> torch -> requirements bersih -> flash_attn opsional -> download model.
- [x] `missing_modules`: verifikasi `torch`, `diffusers`, `transformers`, `einops`, `ftfy` sebelum setup dinyatakan selesai.
- [x] Notebook: cell setup memakai `CUDA_VERSION`, cell environment melaporkan status torch/diffusers/flash_attn.

## Docker image (selesai)

- [x] `Dockerfile`: base `pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime`, FFmpeg, repo Wan2.2, deps disaring.
- [x] `.github/workflows/docker-build.yml`: pembersihan disk, buildx, push Docker Hub via `DOCKER_PAT`.
- [x] `.dockerignore`: `.env` dan artefak besar tidak masuk image.
- [x] `docker/prepare_requirements.py` dan `docker/verify_modules.py`.
- [x] Mode `bake_model` opsional (berisiko kehabisan disk di runner gratis).

## Ganti ke ComfyUI + GGUF Q8_0 (selesai)

- [x] `comfy_workflow.py`: workflow API-format untuk Wan2.2 TI2V-5B GGUF.
- [x] `comfy_client.py`: upload gambar, queue, tunggu, ambil video.
- [x] `video_pipeline.py`: runner diganti dari `generate.py` ke ComfyUI.
- [x] `settings.py`: `wan_config` memakai COMFY_URL dan nama file model GGUF.
- [x] `setup_pipeline.py`: clone ComfyUI + node GGUF, unduh 3 file model.
- [x] `autopilot.run_video_serial`: parameter `comfy_url`.
- [x] Dockerfile: ComfyUI + GGUF, model dibake (total ±12,6 GB).
- [x] `docker/verify_models.py`: cek 3 file model saat build.
- [x] Notebook dibangun ulang dengan panel video ComfyUI.

## Audit kesiapan Vast.ai (selesai)

- [x] `torchvision` dipasang dari index CUDA sebelum requirements ComfyUI (cegah torch turun ke CPU).
- [x] `docker/prepare_comfy_requirements.py` menyaring torch/torchvision dari requirements ComfyUI.
- [x] `docker/download_models.py` memakai Python API, bukan CLI `hf` yang rapuh.
- [x] `docker/verify_models.py` sadar mode BAKE_MODEL (tidak gagal saat mode kode-saja).
- [x] `BAKE_MODEL` diteruskan sebagai ENV agar skrip verifikasi bisa membacanya.
- [x] Cek `torch.version.cuda` saat build untuk memastikan torch tetap build CUDA.
- [x] Workflow: default `bake_model=true`, tag `-code` untuk mode tanpa model.
- [x] Hapus `docker/prepare_requirements.py` yang tidak dipakai lagi.

## Ganti registry ke ghcr.io (selesai)

- [x] Login pakai `GITHUB_TOKEN` + `github.actor` ke `ghcr.io`.
- [x] Permission `packages: write` ditambahkan.
- [x] Tag jadi `ghcr.io/<owner>/dracin:latest` dan `:latest-code`.
- [x] Owner di-lowercase (ghcr.io menolak huruf besar).
- [x] `DOCKER_PAT` tidak dipakai lagi.
- [x] README diperbarui, termasuk cara pull dari ghcr.io di Vast.ai.

## Kembali ke Docker Hub dengan username benar (selesai)

- [x] Username Docker Hub `sujinwo555` dipakai (bukan `github.repository_owner`).
- [x] Username di `env.DOCKER_USERNAME`, bukan secret karena bukan rahasia.
- [x] `DOCKER_PAT` tetap sebagai password (PAT saja cukup, tidak perlu password akun).
- [x] Permission `packages: write` dihapus (tidak perlu untuk Docker Hub).
- [x] README dikembalikan ke Docker Hub.

## Perbaiki unduhan model di Docker (selesai)

- [x] `hf_hub_download` memakai `local_dir` sehingga menghasilkan file asli, bukan symlink.
- [x] `local_dir` diarahkan langsung ke folder ComfyUI (tanpa staging) agar tidak ada salinan ganda, hemat ~12,6 GB disk.
- [x] `download_models.py` dipisah jadi `fetch()` + `main()` agar bisa diuji.
- [x] `test_download_models.py`: cek file asli (bukan symlink), subfolder repo, idempoten, dan jalur gagal.

## Perbaiki arc_outline menimpa naskah (selesai)

- [x] `update_state_atomic` hanya menyimpan episode yang punya `beats` ke `episode_scripts`.
- [x] `episode_cursor` maju hanya untuk episode yang benar-benar ditulis.
- [x] Test regresi ditambahkan di `test_dracin_pipeline.py`.

## UI Gradio + satu perintah `dracin` (selesai)

- [x] `app_gradio.py`: UI Gradio 4 tab, 17 tombol, status + log ber-timestamp tiap tombol.
- [x] `cli.py`: perintah `dracin` menjalankan ComfyUI + UI dalam satu langkah.
- [x] `ui_server.py`: deteksi IP publik instance (VAST_PUBLIC_IPADDR, PUBLIC_IPADDR, hostname -I).
- [x] Upload `.env` dari komputer lokal, dengan cadangan `.env.bak` dan penyamaran kredensial.
- [x] `pyproject.toml`: entry point `dracin` untuk pip install.
- [x] Dockerfile: nano + gradio, perintah `dracin` di PATH, CMD menjalankan `dracin`.
- [x] Workflow: trigger mencakup semua modul kode.

## Verification Log

- 2026-12-13 — `python -m py_compile` + `python test_dracin_pipeline.py` + `python test_video_pipeline.py` — exit 0; self-check lulus.
- 2026-12-13 — `assemble_episode` dengan clip campuran (audio, tanpa audio, resolusi beda) — exit 0; durasi 6.12s sesuai, audio ada.
- 2026-12-13 — `assemble_episode` dengan file korup — ditolak `RuntimeError` (bukan output terpotong).
- 2026-12-13 — runtime UI story + video via ipywidgets 8.1.9 — exit 0; simpan config, upload gambar (SHA-256), clamp mode batch, buat payload.
- 2026-12-13 — `generate_shot_clip` dengan `generate.py` stub — exit 0; argumen CLI terverifikasi sesuai repo Wan2.2.
- 2026-12-13 — `run_story_serial` target 25 dan 100 episode dengan LLM stub — exit 0; cursor 26/101, semua script tersimpan.
- 2026-12-13 — `run_video_serial` 2 episode dengan Wan stub — exit 0; 2 MP4 dibuat dan dicatat di `video_outputs`.
- 2026-12-13 — `create_main_ui` + tombol cek environment — exit 0; status GPU/FFmpeg/repo/model tampil.
- 2026-12-13 — `test_subtitle_pipeline.py` — exit 0; ASS timing, style, netralisasi override code, dan burn ke video.
- 2026-12-13 — posisi subtitle pada frame 1280x720 — baris teks di 650-679 px (92% dari atas), masih di dalam frame.
- 2026-12-13 — `run_video_serial` dengan subtitle — exit 0; `episode_001_sub.mp4` + `episode_001_sub.ass` dibuat, frame terbukti berubah.
- 2026-12-13 — `strip_fence` + `validate_episode` — exit 0; respons berfence lolos, 7 bentuk episode invalid ditolak.
- 2026-12-13 — checkpoint clip — exit 0; run kedua tidak memanggil Wan lagi, clip korup dibuat ulang.
- 2026-12-13 — retry per shot — exit 0; shot gagal sekali berhasil pada percobaan kedua.
- 2026-12-13 — batas biaya `max_calls=4` — exit 0; berhenti sendiri, laporan 4 panggilan lengkap.
- 2026-12-13 — validasi berlapis autopilot — exit 0; episode 90s dan beat tanpa dialogue ditolak, state tidak menyimpan episode invalid.
- 2026-12-13 — end-to-end cerita + video + subtitle + resume — exit 0; 3 script, 2 episode MP4 + ASS, run kedua melewati yang sudah ada.
- 2026-12-13 — `create_main_ui` dengan kontrol baru — exit 0; "Batas panggilan LLM", "Bakar subtitle", "Generate semua episode" tampil.
- 2026-12-13 — `settings.py` membaca `.env` — exit 0; llm/wan/max_calls terbaca, `.env` kosong memberi error jelas.
- 2026-12-13 — isolasi kredensial — exit 0; API key, model, dan endpoint terbukti tidak ada di payload.
- 2026-12-13 — UI .env — exit 0; field manual hilang, tombol memuat model dan `max_calls` dari `.env`.
- 2026-12-13 — verifikasi README — exit 0; semua import, signature fungsi, CLI `--help`, pesan error, contoh kode satu episode, dan struktur `story_state.json` cocok dengan dokumentasi.
- 2026-12-13 — `dracin_pipeline.ipynb` — exit 0; 21 cell (9 code, 12 markdown), semua code cell valid Python, cell cek environment dan diagnosa dieksekusi tanpa error.
- 2026-12-13 — UI penuh di notebook — exit 0; 24 cell (10 code), kedua cell UI dieksekusi, 31 widget terbentuk, tombol simpan config / muat .env / clamp mode batch bekerja.
- 2026-12-13 — upload S3 dengan client tiruan — exit 0; MP4 + ASS terunggah dengan ContentType benar, key dan URL benar, bucket kosong dan file hilang ditolak.
- 2026-12-13 — integrasi autopilot + S3 — exit 0; URL tercatat di `video_urls`, upload gagal tidak menghentikan pipeline, S3 kosong menonaktifkan upload.
- 2026-12-13 — UI S3 di notebook — exit 0; toggle default aktif mengikuti `.env`, tombol `Cek S3` melaporkan bucket, tombol `Gabungkan episode` mengunggah dan menampilkan URL.
- 2026-12-13 — `filter_requirements` — exit 0; `flash_attn`, `torch`, `torchvision`, `xformers` disaring; `diffusers`, `transformers`, `einops`, `ftfy`, `imageio`, `numpy` tetap.
- 2026-12-13 — urutan `setup_all` (mock) — exit 0; clone -> deps(cuda) -> flash_attn opsional -> download; missing module menggagalkan setup dengan pesan jelas.
- 2026-12-13 — cell environment notebook — exit 0; melaporkan status torch/diffusers/flash_attn.
- 2026-12-13 — workflow YAML — exit 0; 7 langkah terbaca, struktur valid.
- 2026-12-13 — `docker/verify_modules.py` — exit 0 di dalam image (di lokal exit 1 karena diffusers belum ada, sesuai harapan).
- 2026-12-13 — penyaringan requirements untuk image — exit 0; flash-attn, torch, torchvision, xformers disaring.
- 2026-12-13 — ukuran model HF diverifikasi 31,9 GB; hitungan disk runner gratis ~40 GB tersedia vs ~42 GB kebutuhan (tipis).
- 2026-12-13 — GGUF Q8_0 diverifikasi 5,03 GB; total dengan encoder + VAE = 12,6 GB, muat di runner gratis.
- 2026-12-13 — dukungan GGUF di diffusers diperiksa: `WanTransformer3DModel` tidak punya `from_single_file`, `pipeline_wan.py` tanpa GGUF; hanya ComfyUI-GGUF yang mendukung.
- 2026-12-13 — `comfy_workflow.build_workflow` — exit 0; loader GGUF, seed, frames 4n+1, start_image, validasi parameter.
- 2026-12-13 — `comfy_client` dengan server tiruan — exit 0; upload, queue, wait, fetch video.
- 2026-12-13 — `test_comfy_pipeline.py` — exit 0; workflow, client, dan integrasi video_pipeline.
- 2026-12-13 — autopilot + ComfyUI tiruan — exit 0; 3 clip digabung, subtitle dibakar, episode MP4 dibuat.
- 2026-12-13 — notebook dibangun ulang — exit 0; 25 cell, kedua cell UI dieksekusi, tombol Cek ComfyUI melaporkan versi dan status node GGUF.
- 2026-12-13 — audit dependency Docker — exit 0; semua paket comfy-* ada di PyPI, node UnetLoaderGGUF terverifikasi di source ComfyUI-GGUF.
- 2026-12-13 — penyaringan requirements ComfyUI — exit 0; torch/torchvision disaring, 9 baris sisanya tetap.
- 2026-12-13 — `verify_models.py` dua mode — exit 0 saat BAKE_MODEL=false, exit 1 saat BAKE_MODEL=true tanpa model.
- 2026-12-13 — workflow YAML — exit 0; default bake_model=true, tag `-code` untuk mode kode-saja.
- 2026-12-14 — login Docker Hub gagal: `jayras150` tidak ada di Docker Hub (HTTP 404), jadi `github.repository_owner` bukan username Docker Hub.
- 2026-12-14 — workflow diganti ke ghcr.io — exit 0; YAML valid, permission packages:write, tanpa rujukan DOCKER_PAT.
- 2026-12-14 — dikembalikan ke Docker Hub — exit 0; username `sujinwo555` dari env, password tetap `secrets.DOCKER_PAT`.
- 2026-12-14 — build Docker Hub gagal di langkah build: `FileNotFoundError` pada file model karena `shutil.move` memindahkan symlink dari `hf_hub_download`, bukan file aslinya.
- 2026-12-14 — perbaikan `download_models.py` — exit 0; `test_download_models.py` lulus (file asli bukan symlink, subfolder repo, idempoten, jalur gagal).
- 2026-12-14 — build image berhasil: run 49250212217 success 22m0s, image 15,64 GB di Docker Hub, model terverifikasi (unet 5,03 GB, encoder 6,27 GB, vae 1,31 GB), torch 2.5.1+cu124.
- 2026-12-14 — bug `episode needs non-empty beats` direproduksi: arc_outline menimpa naskah episodes_batch. Diperbaiki, lalu diverifikasi end-to-end (3 episode, semua punya beats, `episodes_to_shots` berhasil).
- 2026-12-14 — UI Gradio dijalankan lewat `dracin` — exit 0; HTTP 200, 78 komponen, 17 tombol terhubung, 4 tab terbaca.
- 2026-12-14 — `test_gradio_app.py` — exit 0; handler lengkap, status+log ber-timestamp, prasyarat kosong tidak crash, JSON rusak ditolak, upload .env menyamarkan kredensial.
- 2026-12-14 — perbaikan dari test: `do_status` dan `do_list_outputs` disamakan mengembalikan (status, log); `os` diimport di app_gradio; `show_api` dihapus dan `theme` dipindah ke `launch()` untuk Gradio 6.

Catatan: `pnpm typecheck`/`pnpm test` tidak relevan (proyek Python-only).

Catatan: inferensi Wan nyata belum diuji; memerlukan GPU, repo Wan2.2, dan checkpoint `Wan2.2-TI2V-5B` di Vast.ai.
