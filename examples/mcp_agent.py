"""DjongPY example: exposing validated RPC actions as AI-ready MCP tools and llms.txt."""

from __future__ import annotations

from djongpy import create_app, s

app = create_app(name="DjongPY MCP Agent Demo")
app.enable_mcp()

NOTES = app.db


@app.action(
    "notes.add",
    s.object({
        "title": s.string().min(1).max(120).describe("Short note title"),
        "body": s.string().default("").describe("Optional note content"),
    }).describe("Create a new note in DjongDB"),
)
def add_note(data, ctx):
    return NOTES.insert("notes", {"title": data["title"], "body": data["body"]})


@app.action(
    "notes.list",
    s.object({}).describe("List all saved notes"),
)
def list_notes(data, ctx):
    return NOTES.all("notes")


@app.get("/")
def index(ctx):
    ctx.page(
        title="DjongPY MCP Agent Demo",
        body=(
            "<h1>DjongPY MCP Agent Demo</h1>"
            "<p>Inspect <code>GET /__djong/llms.txt</code> or send JSON-RPC 2.0 requests to "
            "<code>POST /__djong/mcp</code>.</p>"
        ),
    )


if __name__ == "__main__":
    app.listen(8000)
