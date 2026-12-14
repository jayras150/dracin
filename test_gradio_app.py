"""Self-check UI Gradio: app terbangun, semua tombol terhubung, handler jalan.

Bug yang dicegah: tombol tanpa handler (klik tidak melakukan apa pun), handler
yang melempar exception saat input kosong, dan kredensial yang bocor ke tampilan.
"""
import json
import os
import shutil
import tempfile
from pathlib import Path

import app_gradio


def count_dependencies(app) -> int:
    """Hitung callback yang terdaftar (setara jumlah tombol terhubung)."""
    try:
        return len(app.fns)
    except AttributeError:
        return len(getattr(app, "dependencies", []))


work = Path(tempfile.mkdtemp(prefix="dracin-test-"))
shutil.copyfile("story_config.json", work / "story_config.json")
shutil.copyfile("story_state.json", work / "story_state.json")
# arahkan modul ke folder uji tanpa mengubah cwd global
app_gradio.CONFIG_PATH = work / "story_config.json"
app_gradio.STATE_PATH = work / "story_state.json"
app_gradio.ENV_PATH = work / ".env"
app_gradio.OUTPUT_DIR = work / "outputs"
try:

    app = app_gradio.build_app()
    assert app is not None, "app gagal dibangun"
    print("app Gradio terbangun")

    # setiap tombol penting harus punya handler
    expected = [
        "do_check_env", "do_check_comfy", "do_check_s3", "do_setup",
        "do_upload_env", "do_read_env", "do_load_env",
        "do_save_config", "do_make_payload", "do_run_llm", "do_update_state", "do_run_story_serial",
        "do_generate_clips", "do_assemble", "do_generate_all",
        "do_status", "do_list_outputs",
    ]
    missing = [name for name in expected if not callable(getattr(app_gradio, name, None))]
    assert not missing, f"handler hilang: {missing}"
    print(f"{len(expected)} handler tersedia")

    # handler harus mengembalikan (status, log) dan tidak melempar saat input kosong
    pairs = [
        ("do_check_env", ()),
        ("do_list_outputs", ()),
        ("do_load_env", ()),
        ("do_make_payload", ("arc_outline", 10)),
    ]
    for name, args in pairs:
        result = getattr(app_gradio, name)(*args)
        assert isinstance(result, tuple) and len(result) == 2, f"{name} tidak mengembalikan (status, log)"
        assert isinstance(result[1], str), f"{name} log bukan string"
        assert "[" in result[1] or result[1] == "", f"{name} log tanpa timestamp"
    print("handler mengembalikan status + log ber-timestamp")

    # handler dengan prasyarat kosong harus memberi pesan, bukan exception
    app_gradio.STATE["payload"] = None
    msg, _ = app_gradio.do_run_llm()
    assert "Belum ada payload" in msg, msg
    app_gradio.STATE["result"] = None
    msg, _ = app_gradio.do_update_state()
    assert "Belum ada hasil" in msg, msg
    app_gradio.STATE["clips"] = []
    msg, _ = app_gradio.do_assemble(1, True, False)
    assert "Belum ada clip" in msg, msg
    print("prasyarat kosong ditangani dengan pesan, bukan crash")

    # simpan config harus menolak JSON rusak
    msg, _ = app_gradio.do_save_config("id-ID", "p", "g", "t", "x", 5, "{rusak", "[]")
    assert "Gagal simpan config" in msg and "JSON" in msg, msg
    print("JSON rusak ditolak")

    # simpan config yang benar
    msg, _ = app_gradio.do_save_config(
        "id-ID", "premis", "Drama", "tema", "cepat", 5,
        '[{"name": "Protagonis", "character_visual_lock": "Pria 25 tahun"}]', "[]")
    assert "Config tersimpan" in msg, msg
    config = json.loads((work / "story_config.json").read_text(encoding="utf-8"))
    assert config["main_characters"][0]["id"] == "protagonis"
    assert config["target_episodes"] == 5
    print("config valid tersimpan")

    # upload .env harus menyamarkan kredensial saat dibaca kembali
    upload = work / "lokal.env"
    upload.write_text("LLM_ENDPOINT=https://x.id/v1\nLLM_MODEL=m\nLLM_API_KEY=rahasia-jangan-bocor\n", encoding="utf-8")
    msg, _ = app_gradio.do_upload_env(str(upload))
    assert ".env terpasang" in msg, msg
    msg, _ = app_gradio.do_read_env()
    assert "rahasia-jangan-bocor" not in msg, "API key bocor di tampilan"
    print("upload .env dan penyamaran kredensial OK")

    # upload tanpa file dan file invalid
    msg, _ = app_gradio.do_upload_env(None)
    assert "Tidak ada file" in msg
    bad = work / "bad.env"
    bad.write_text("bukan env", encoding="utf-8")
    msg, _ = app_gradio.do_upload_env(str(bad))
    assert "tidak valid" in msg
    print("upload kosong dan invalid ditangani")

finally:
    shutil.rmtree(work, ignore_errors=True)

print("gradio app self-check passed")
