# Graph Report - dracin  (2026-12-14)

## Corpus Check
- 16 files · ~9,231 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: .example 1, (none) 1, .ipynb 1)

## Summary
- 214 nodes · 461 edges · 9 communities
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 31 edges (avg confidence: 0.94)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- setup_pipeline.py
- Storytelling Skill
- dracin_pipeline.py
- run_video_serial
- Dracin Autopilot
- test_vastai_episode.py
- autopilot.py
- subtitle_pipeline.py
- video_pipeline.py

## God Nodes (most connected - your core abstractions)
1. `run_video_serial()` - 18 edges
2. `run_story_serial()` - 15 edges
3. `Dracin Autopilot` - 13 edges
4. `11. Pemecahan masalah` - 13 edges
5. `setup_all()` - 12 edges
6. `Plan` - 12 edges
7. `assemble_episode()` - 11 edges
8. `generate_shot_clip()` - 11 edges
9. `Verification Log` - 10 edges
10. `add_subtitles()` - 10 edges

## Surprising Connections (you probably didn't know these)
- `Tahap video (selesai)` --references--> `episodes_to_shots()`  [INFERRED]
  PLAN.md → dracin_pipeline.py
- ``Wan shot N gagal setelah 3 percobaan`` --references--> `generate_shot_clip()`  [INFERRED]
  README.md → video_pipeline.py
- `Hardening produksi (selesai)` --references--> `max_calls()`  [INFERRED]
  PLAN.md → settings.py
- `Verification Log` --references--> `max_calls()`  [INFERRED]
  PLAN.md → settings.py
- `Verification Log` --references--> `filter_requirements()`  [INFERRED]
  PLAN.md → setup_pipeline.py

## Import Cycles
- None detected.

## Communities (9 total, 0 thin omitted)

### Community 0 - "setup_pipeline.py"
Cohesion: 0.16
Nodes (15): Perbaikan setup dependency (selesai), check_environment(), clone_wan_repo(), detect_paths(), download_wan_model(), filter_requirements(), install_flash_attn(), install_torch() (+7 more)

### Community 1 - "Storytelling Skill"
Cohesion: 0.50
Nodes (3): Kontrak respons, Pemakaian, Storytelling Skill

### Community 2 - "dracin_pipeline.py"
Cohesion: 0.12
Nodes (19): run_story_serial(), finish(), report(), _ask(), _ask_characters(), build_context_payload(), call_llm(), create_story_config() (+11 more)

### Community 3 - "run_video_serial"
Cohesion: 0.20
Nodes (8): strip_fence(), Dokumentasi & UI notebook (selesai), Hardening produksi (selesai), Plan, Setup & autopilot (selesai), Subtitle (selesai), Tahap cerita (selesai), Tahap video (selesai)

### Community 4 - "Dracin Autopilot"
Cohesion: 0.04
Nodes (44): 10. Penyimpanan S3 (opsional), 11. Pemecahan masalah, 12. Catatan produksi, 1. Prasyarat, 2. Konfigurasi `.env`, 3. Menjalankan lewat notebook (cara utama), 4. Menggunakan UI di notebook, 5. Menjalankan lewat CLI (+36 more)

### Community 5 - "test_vastai_episode.py"
Cohesion: 0.12
Nodes (13): run_video_serial(), Konfigurasi .env (selesai), Penyimpanan S3 (selesai), env_file(), _get(), hf_token(), llm_config(), _load_env_file() (+5 more)

### Community 6 - "autopilot.py"
Cohesion: 0.23
Nodes (5): check_storage(), _client(), object_key(), upload_episode(), upload_file()

### Community 7 - "subtitle_pipeline.py"
Cohesion: 0.19
Nodes (9): add_subtitles(), _ass_time(), _beat_seconds(), build_ass_subtitles(), burn_subtitles(), default_font(), _dialogue_lines(), _escape_filter_path() (+1 more)

### Community 8 - "video_pipeline.py"
Cohesion: 0.22
Nodes (9): Perbaikan bug hasil audit (selesai), Verification Log, assemble_episode(), build_shot_manifest(), generate_episode_clips(), generate_shot_clip(), normalize_clip(), probe() (+1 more)

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `generate_shot_clip()` connect `video_pipeline.py` to `setup_pipeline.py`, `Dracin Autopilot`, `test_vastai_episode.py`?**
  _High betweenness centrality (0.351) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `run_video_serial()` (e.g. with `Penyimpanan S3 (selesai)` and `Verification Log`) actually correct?**
  _`run_video_serial()` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `dracin_pipeline.py` be split into smaller, more focused modules?**
  _Cohesion score 0.12317073170731707 - nodes in this community are weakly interconnected._
- **Why does ``Wan shot N gagal setelah 3 percobaan`` connect `Dracin Autopilot` to `video_pipeline.py`?**
  _High betweenness centrality (0.329) - this node is a cross-community bridge._
- **Should `Dracin Autopilot` be split into smaller, more focused modules?**
  _Cohesion score 0.044444444444444446 - nodes in this community are weakly interconnected._
- **Should `test_vastai_episode.py` be split into smaller, more focused modules?**
  _Cohesion score 0.11954022988505747 - nodes in this community are weakly interconnected._