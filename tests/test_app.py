"""Routers per resource, docs that list every documented error with an example and nothing a call cannot
answer, one set of handlers for every error -- the refusals, the framework's own 404/405 and the unexpected."""
import ast
import json
import logging
import subprocess
import sys
from pathlib import Path

from groundbook.handlers import PROBLEM

PKG = Path(__file__).resolve().parent.parent / "groundbook"
#  every 4xx type
ERRORS = {"/errors/validation", "/errors/bad-interval", "/errors/no-such-ground", "/errors/no-such-booking", "/errors/overlap",
          "/errors/already-started", "/errors/already-over", "/errors/cancelled"}
#  every answer each operation can give, and nothing else (no stock 422 where there is no body; 500 everywhere)
ANSWERS = {
    ("get", "/venues/{venue}/grounds"): {"200", "404", "500"},
    ("get", "/venues/{venue}/event-types"): {"200", "404", "500"},
    ("get", "/venues/{venue}/grounds/{ground}/day"): {"200", "400", "404", "500"},
    ("post", "/bookings"): {"201", "400", "404", "409", "422", "500"},
    ("get", "/bookings/{booking_id}"): {"200", "404", "500"},
    ("post", "/bookings/{booking_id}/confirm"): {"200", "404", "409", "500"},
    ("post", "/bookings/{booking_id}/cancel"): {"200", "404", "409", "500"},
    ("post", "/bookings/{booking_id}/move"): {"200", "400", "404", "409", "422", "500"},
    ("get", "/settings"): {"200", "500"},
    ("get", "/healthz"): {"200", "500"},
}


def examples(op, status):
    content = op["responses"][status]["content"][PROBLEM]
    return {ex["type"]: ex for ex in ([content["example"]] if "example" in content else [v["value"] for v in content["examples"].values()])}


def test_docs_render_and_list_every_endpoint_with_a_summary_and_a_tag(client):
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert set(paths) == {"/venues/{venue}/grounds", "/venues/{venue}/event-types", "/venues/{venue}/grounds/{ground}/day", "/bookings",
                          "/bookings/{booking_id}", "/bookings/{booking_id}/confirm", "/bookings/{booking_id}/cancel", "/bookings/{booking_id}/move",
                          "/settings", "/healthz"}
    assert {t["name"] for t in spec["tags"]} == {"grounds", "bookings", "moves", "settings"}
    for path, ops in paths.items():
        for op in ops.values():
            assert op.get("summary") and len(op.get("tags", [])) == 1, path
    tags = {(m, p): op["tags"][0] for p, ops in paths.items() for m, op in ops.items()}
    assert tags == {("get", "/venues/{venue}/grounds"): "grounds", ("get", "/venues/{venue}/event-types"): "grounds",
                    ("get", "/venues/{venue}/grounds/{ground}/day"): "grounds", ("post", "/bookings"): "bookings",
                    ("get", "/bookings/{booking_id}"): "bookings", ("post", "/bookings/{booking_id}/confirm"): "bookings",
                    ("post", "/bookings/{booking_id}/cancel"): "bookings", ("post", "/bookings/{booking_id}/move"): "moves",
                    ("get", "/settings"): "settings", ("get", "/healthz"): "settings"}


def test_unexpected_exception_is_a_generic_problem_and_its_path_is_logged(app, client, caplog):
    @app.get("/boom", include_in_schema=False)
    def boom():
        raise RuntimeError("secret detail")

    caplog.set_level(logging.INFO)
    r = client.get("/boom")
    assert r.status_code == 500 and r.headers["content-type"].startswith(PROBLEM)
    assert r.json() == {"type": "/errors/internal", "title": "Something went wrong", "status": 500, "detail": "The request could not be completed"}
    assert "secret detail" not in r.text and "Traceback" not in r.text
    lines = [rec.getMessage() for rec in caplog.records]
    assert "unhandled error method=GET path=/boom" in lines, "the exception is logged with its path"
    assert "request method=GET path=/boom status=500" in lines, "and the request still gets its one line"
    assert not any("request_id" in line for line in lines)
