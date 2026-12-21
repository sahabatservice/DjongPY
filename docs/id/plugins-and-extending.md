**Bahasa:** [English](../plugins-and-extending.md) | **Bahasa Indonesia**

# Plugin & Ekstensi DjongPY

Setiap plugin di `DjongPY` bisa dipasang, dinonaktifkan sementara, diaktifkan kembali, atau dilepas total beserta fungsi cleanup (`teardown`).

```python
from djongpy import create_app

app = create_app()
app.use_defaults({"security": True, "rate_limit": True, "cors": True})

app.disable_plugin("djong:rate-limit")
app.enable_plugin("djong:rate-limit")
app.unplug("djong:cors")
```
