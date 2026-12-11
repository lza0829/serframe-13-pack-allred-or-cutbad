"""串帧控制面：只回 title/summary/lines/table/report，禁止把原始结构包甩给页面。"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from harness import batch_gate, roster_check, suite

app = FastAPI(title="串帧", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def ui_only(payload: dict) -> dict:
    out: dict[str, Any] = {
        "title": payload.get("title") or "",
        "summary": payload.get("summary") or "",
        "lines": list(payload.get("lines") or []),
    }
    if payload.get("table") is not None:
        out["table"] = payload["table"]
    if payload.get("batch_table") is not None:
        out["batch_table"] = payload["batch_table"]
    if payload.get("details") is not None:
        out["details"] = payload["details"]
    if payload.get("policy"):
        out["policy"] = payload["policy"]
    if payload.get("report"):
        out["report"] = payload["report"]
    if "ok" in payload:
        out["ok"] = bool(payload["ok"])
    return out


@app.get("/api/health")
def health():
    return ui_only(
        {
            "title": "健康",
            "summary": "串帧控制面可用",
            "lines": ["异步成帧观测就绪"],
            "ok": True,
        }
    )


@app.get("/api/catalog")
def api_catalog():
    return ui_only(suite.catalog_view())


@app.post("/api/txwave")
def api_txwave():
    return ui_only(suite.run_tx_wave())


@app.get("/api/rxbytes")
def api_rxbytes():
    return ui_only(suite.rx_view())


@app.get("/api/edges")
def api_edges():
    return ui_only(suite.edges_view())


@app.post("/api/parity")
def api_parity():
    return ui_only(suite.parity_view())


@app.post("/api/baud")
def api_baud():
    return ui_only(suite.baud_view())


@app.post("/api/break")
def api_break():
    return ui_only(suite.break_view())


@app.get("/api/loop")
def api_loop():
    return ui_only(suite.loop_view())


@app.post("/api/neighbor")
def api_neighbor():
    return ui_only(suite.neighbor_view())


@app.post("/api/synth")
def api_synth():
    return ui_only(suite.run_synth())


@app.post("/api/suite")
def api_suite():
    return ui_only(suite.run_suite())


@app.get("/api/batch/policy")
def api_batch_policy():
    return ui_only(batch_gate.policy_view())


@app.post("/api/batch/policy/{rule}")
def api_batch_policy_switch(rule: str):
    try:
        return ui_only(batch_gate.switch_policy(rule))
    except ValueError as exc:
        return ui_only(
            {
                "title": "有效过关名册",
                "summary": str(exc),
                "lines": [],
                "ok": False,
            }
        )


@app.get("/api/batch/roster")
def api_batch_roster():
    return ui_only(batch_gate.roster_view())


@app.post("/api/batch/gate")
def api_batch_gate():
    return ui_only(batch_gate.gate_view())


@app.get("/api/batch/crosscheck")
def api_batch_crosscheck():
    return ui_only(roster_check.crosscheck_view())


@app.get("/api/guide")
def api_guide():
    return ui_only(suite.guide_view())
