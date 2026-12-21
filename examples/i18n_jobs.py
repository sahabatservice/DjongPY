"""DjongPY example: i18n locale negotiation and priority background job queue."""

from __future__ import annotations

from djongpy import create_app, s

app = create_app(name="DjongPY i18n & Jobs Demo")

# Register English and Indonesian message catalogs
app.i18n.add("en", {
    "greeting": "Hello, {name}!",
    "queued": "Job {job_id} queued for {email}.",
})
app.i18n.add("id", {
    "greeting": "Halo, {name}!",
    "queued": "Job {job_id} masuk antrean untuk {email}.",
})

# Register background job processor with retry support
SENT_LOG: list[dict[str, str]] = []


def send_email_job(payload: dict[str, str]) -> dict[str, str]:
    if payload.get("fail"):
        raise RuntimeError("Simulated SMTP outage")
    SENT_LOG.append(payload)
    return {"delivered_to": payload["email"]}


app.queue.register("email.send", send_email_job)


@app.get("/hello")
def hello(ctx):
    locale = ctx.i18n.resolve_locale(
        query_lang=ctx.query.get("lang"),
        accept_language=ctx.headers.get("accept-language"),
    )
    name = ctx.query.get("name", "Nusantara")
    ctx.json({"locale": locale, "message": ctx.i18n.t("greeting", locale, {"name": name})})


@app.action("email.enqueue", s.object({"email": s.string().email(), "priority": s.number().int().default(5)}))
def enqueue_email(data, ctx):
    job_id = ctx.queue.enqueue("email.send", {"email": data["email"]}, priority=data["priority"])
    locale = ctx.i18n.resolve_locale(accept_language=ctx.headers.get("accept-language"))
    return {"job_id": job_id, "notice": ctx.i18n.t("queued", locale, {"job_id": job_id, "email": data["email"]})}


@app.post("/jobs/run")
async def run_jobs(ctx):
    summary = await ctx.queue.process_all()
    ctx.json({"summary": summary, "sent": SENT_LOG, "dlq": ctx.queue.dlq})


if __name__ == "__main__":
    app.listen(8000)
