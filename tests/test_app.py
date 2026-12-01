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
