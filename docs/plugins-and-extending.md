**Languages:** **English** | [Bahasa Indonesia](./id/plugins-and-extending.md)

# Plugins & Extending DjongPY

Every plugin in `DjongPY` can be installed, temporarily disabled, re-enabled, or completely unplugged with teardown cleanup.

```python
from djongpy import create_app

app = create_app()
app.use_defaults({"security": True, "rate_limit": True, "cors": True})

app.disable_plugin("djong:rate-limit")
app.enable_plugin("djong:rate-limit")
app.unplug("djong:cors")
```

## Authoring a Custom Plugin

```python
def audit_plugin():
    def setup(app):
        async def mw(ctx, next_fn):
            ctx.res_headers["x-audited"] = "true"
            await next_fn()
        app.use(mw, plugin_name="custom:audit")
        return lambda a: print("Audit plugin removed")
    return {"name": "custom:audit", "version": "1.0.0", "setup": setup}
```
