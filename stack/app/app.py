import errno
from pathlib import Path
import tempfile

from flask import Flask, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

app = Flask(__name__)
requests = Counter("lab_http_requests_total", "Synthetic lab HTTP requests", ["route", "status"])
write_failures = Counter("lab_write_errors_total", "Failed writes to disposable lab storage")
write_failures.inc(0)


def result(route, body, status=200):
    requests.labels(route=route, status=str(status)).inc()
    return Response(body + "\n", status=status, mimetype="text/plain")


@app.get("/")
def home():
    return result("/", "Docker on AWS troubleshooting lab is running.")


@app.get("/healthz")
def health():
    return Response("ok\n", mimetype="text/plain")


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)


@app.post("/write-test")
def write_test():
    try:
        with tempfile.TemporaryFile(dir=Path("/lab-data")) as handle:
            handle.write(b"lab\n" * 1024)
            handle.flush()
    except OSError as exc:
        write_failures.inc()
        app.logger.warning("Synthetic write failed with errno %s", exc.errno)
        code = 507 if exc.errno == errno.ENOSPC else 500
        return result("/write-test", "Synthetic write failed.", code)
    return result("/write-test", "Synthetic write succeeded.")
