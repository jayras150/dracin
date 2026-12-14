# Storytelling Skill

Instruksi ini otomatis disertakan oleh `build_context_payload` pada field `storytelling_skill`. Sumber tunggal aturan ada di `dracin_pipeline.py` agar payload dan endpoint caller selalu konsisten.

Skill mengutamakan kontinuitas state, character visual lock, episode cursor, batas batch, struktur beat, hook, cliffhanger, sebab-akibat, validasi konflik, dan output JSON-only.

Jangan menaruh API key, endpoint URL, model runtime, atau kredensial di file ini maupun prompt cerita.

## Kontrak respons

```json
{
  "mode": "arc_outline|episodes_batch",
  "episodes": [],
  "continuity_notes": [],
  "validation_warnings": []
}
```

`episodes` harus berisi 10-20 item untuk `arc_outline`, atau 1-3 item untuk `episodes_batch`. Jika informasi tidak cukup, gunakan `validation_warnings`, bukan mengarang fakta kontinuitas.

## Pemakaian

```python
from dracin_pipeline import build_context_payload
payload = build_context_payload(config, state, current_arc, "arc_outline")
```

`payload["storytelling_skill"]` otomatis ikut terkirim ke LLM.
