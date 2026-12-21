"""Minimal DjongPY full-stack example with SSR, Zero-API RPC, SQLite, and MCP."""

from djongpy import create_app, s

app = create_app(name="DjongPY Todo Demo")
app.enable_mcp()

app.sql.migrate(
    [
        {
            "id": "001_todos",
            "sql": "CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, done INTEGER DEFAULT 0);",
        }
    ]
)
todos = app.sql.table("todos")


@app.get("/")
def home(ctx):
    ctx.page(
        title="DjongPY Todo Demo",
        body="<h1>DjongPY Todo Demo</h1><p>Try POST /__djong/rpc/todos.create or GET /__djong/health</p>",
    )


@app.action("todos.list")
def list_todos(data, ctx):
    return todos.find_all()


@app.action("todos.create", s.object({"title": s.string().min(1).max(120)}))
def create_todo(data, ctx):
    return todos.insert({"title": data["title"], "done": 0})


if __name__ == "__main__":
    app.listen(8000)
