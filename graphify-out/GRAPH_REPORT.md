# Graph Report - dracin  (2026-12-14)

## Corpus Check
- 24 files · ~12,439 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 5 file(s) not represented in the graph (top: (none) 3, .example 1, .ipynb 1)

## Summary
- 306 nodes · 596 edges · 11 communities
- Extraction: 94% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 33 edges (avg confidence: 0.93)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `cc434878`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- setup_pipeline.py
- comfy_client.py
- dracin_pipeline.py
- run_video_serial
- Dracin Autopilot
- test_vastai_episode.py
- autopilot.py
- subtitle_pipeline.py
- video_pipeline.py
- with
- 13. Pemecahan masalah

## God Nodes (most connected - your core abstractions)
1. `run_video_serial()` - 21 edges
2. `Plan` - 15 edges
3. `Dracin Autopilot` - 15 edges
4. `13. Pemecahan masalah` - 15 edges
5. `run_story_serial()` - 15 edges
6. `generate_shot_clip()` - 12 edges
7. `assemble_episode()` - 11 edges
8. `setup_comfy()` - 11 edges
9. `with` - 10 edges
10. `add_subtitles()` - 10 edges

## Surprising Connections (you probably didn't know these)
- ``node type UnetLoaderGGUF tidak dikenal`` --references--> `setup_comfy()`  [INFERRED]
  README.md → setup_pipeline.py
- ``Wan shot N gagal setelah 3 percobaan`` --references--> `generate_shot_clip()`  [INFERRED]
  README.md → video_pipeline.py
- ``ComfyUI menolak request` / `node type UnetLoaderGGUF tidak dikenal`` --references--> `setup_comfy()`  [INFERRED]
  README.md → setup_pipeline.py
- `Tahap video (selesai)` --references--> `episodes_to_shots()`  [INFERRED]
  PLAN.md → dracin_pipeline.py
- `Perbaikan bug hasil audit (selesai)` --references--> `save_json()`  [INFERRED]
  PLAN.md → dracin_pipeline.py

## Import Cycles
- None detected.

## Communities (11 total, 0 thin omitted)

### Community 0 - "setup_pipeline.py"
Cohesion: 0.12
Nodes (10): check_environment(), clone_comfy(), _comfy_dir(), download_models(), install_comfy_deps(), missing_modules(), _model_ready(), _run() (+2 more)

### Community 1 - "comfy_client.py"
Cohesion: 0.13
Nodes (11): check_server(), _collect_videos(), fetch_video(), generate(), _get_json(), _post_json(), queue_prompt(), upload_image() (+3 more)

### Community 2 - "dracin_pipeline.py"
Cohesion: 0.13
Nodes (18): _ask(), _ask_characters(), build_context_payload(), call_llm(), create_story_config(), _json(), run_interactive(), save_json() (+10 more)

### Community 3 - "run_video_serial"
Cohesion: 0.17
Nodes (10): episodes_to_shots(), Audit kesiapan Vast.ai (selesai), Docker image (selesai), Dokumentasi & UI notebook (selesai), Perbaikan setup dependency (selesai), Plan, Setup & autopilot (selesai), Subtitle (selesai) (+2 more)

### Community 4 - "Dracin Autopilot"
Cohesion: 0.04
Nodes (46): 10. Model video: Wan2.2 TI2V-5B GGUF, 11. Penyimpanan S3 (opsional), 12. Docker image (untuk Vast.ai), 14. Catatan produksi, 1. Prasyarat, 2. Konfigurasi `.env`, 3. Menjalankan lewat notebook (cara utama), 4. Menggunakan UI di notebook (+38 more)

### Community 5 - "test_vastai_episode.py"
Cohesion: 0.09
Nodes (19): run_story_serial(), finish(), report(), run_video_serial(), load_json(), record_video_output(), Ganti ke ComfyUI + GGUF Q8_0 (selesai), Konfigurasi .env (selesai) (+11 more)

### Community 6 - "autopilot.py"
Cohesion: 0.25
Nodes (5): check_storage(), _client(), object_key(), upload_episode(), upload_file()

### Community 7 - "subtitle_pipeline.py"
Cohesion: 0.19
Nodes (9): add_subtitles(), _ass_time(), _beat_seconds(), build_ass_subtitles(), burn_subtitles(), default_font(), _dialogue_lines(), _escape_filter_path() (+1 more)

### Community 8 - "video_pipeline.py"
Cohesion: 0.15
Nodes (10): build_workflow(), Perbaikan bug hasil audit (selesai), Verification Log, assemble_episode(), build_shot_manifest(), generate_episode_clips(), generate_shot_clip(), normalize_clip() (+2 more)

### Community 9 - "with"
Cohesion: 0.06
Nodes (34): default, description, type, permissions, runs-on, steps, timeout-minutes, env (+26 more)

### Community 10 - "13. Pemecahan masalah"
Cohesion: 0.13
Nodes (15): 13. Pemecahan masalah, `beat N tanpa dialogue (subtitle akan kosong)`, Build Docker gagal: `no space left on device`, `ComfyUI atau model belum siap`, `ComfyUI menolak request` / `node type UnetLoaderGGUF tidak dikenal`, `ComfyUI tidak bisa dihubungi`, `dependency belum lengkap: ...`, `durasi episode X tidak sesuai total clip Y` (+7 more)

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `13. Pemecahan masalah` connect `13. Pemecahan masalah` to `Dracin Autopilot`?**
  _High betweenness centrality (0.279) - this node is a cross-community bridge._
- **Are the 4 inferred relationships involving `run_video_serial()` (e.g. with `report()` and `Ganti ke ComfyUI + GGUF Q8_0 (selesai)`) actually correct?**
  _`run_video_serial()` has 4 INFERRED edges - model-reasoned connections that need verification._
- **Should `setup_pipeline.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12096774193548387 - nodes in this community are weakly interconnected._
- **Why does `Dracin Autopilot` connect `Dracin Autopilot` to `13. Pemecahan masalah`?**
  _High betweenness centrality (0.242) - this node is a cross-community bridge._
- **Should `comfy_client.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12643678160919541 - nodes in this community are weakly interconnected._
- **Why does `generate_shot_clip()` connect `video_pipeline.py` to `comfy_client.py`, `13. Pemecahan masalah`, `test_vastai_episode.py`?**
  _High betweenness centrality (0.219) - this node is a cross-community bridge._
- **Should `dracin_pipeline.py` be split into smaller, more focused modules?**
  _Cohesion score 0.13333333333333333 - nodes in this community are weakly interconnected._