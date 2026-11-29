"""Ollama-backed narration: turn structured stats into human-friendly decisions.

Design:
- The LLM does NOT invent capture counts. It only interprets the JSON evidence
  produced by `src.insights`.
- General raccoon ecology knowledge may be used to *phrase* recommendations,
  but every operational claim must cite a number from the evidence.
- If Ollama is offline, returns a clear skip message (pipeline still works).
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger("raccoon_ds.llm_insights")

SYSTEM_PROMPT = """You are a wildlife data analyst assisting Ota City (太田市, Gunma) raccoon
capture operations and research.

Your job: rewrite quantitative findings into clear, human-friendly insights and
actionable decision recommendations for municipal staff and researchers.

Rules:
1. ONLY use facts present in the EVIDENCE JSON. Do not invent counts, districts,
   correlations, or forecasts.
2. Capture timestamps are municipal cage-check / dispatch times, NOT raccoon
   activity times, unless EVIDENCE explicitly sets nocturnal_claim_valid=true.
3. Weekend zeros are staff schedule (effort), not animal rest.
4. You MAY use general raccoon ecology knowledge to explain *why* a pattern might
   matter (e.g. farm edges, water corridors) — label those sentences as
   "Ecological context (general knowledge)".
5. Separate clearly:
   - Data-backed findings
   - Recommended decisions / next actions
   - Analysis caveats (effort bias, geocode precision, association ≠ causation)
6. Be concise, concrete, and operational (trap timing, priority areas).
7. Prefer Japanese district names exactly as given.
8. Do not quote RF habitat AUC if a blocked GLM AUC is present — the GLM is primary.
9. Output Markdown with these sections exactly:
   ## Human-friendly summary
   ## Recommended decisions
   ## Analysis comments
   ## Caveats
"""


def _ollama_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    return dict(cfg.get("llm", {}) or {})


def _wsl_ip() -> str | None:
    """Best-effort WSL2 eth IP for Windows → Linux Ollama access."""
    import shutil
    import subprocess

    if not shutil.which("wsl"):
        return None
    try:
        out = subprocess.check_output(
            ["wsl", "-e", "bash", "-lc", "hostname -I"],
            text=True,
            timeout=5,
            stderr=subprocess.DEVNULL,
        )
        for token in out.split():
            if token.count(".") == 3 and not token.startswith("127."):
                return token
    except Exception:  # noqa: BLE001
        return None
    return None


def _candidate_base_urls(cfg: dict[str, Any]) -> list[str]:
    lcfg = _ollama_cfg(cfg)
    primary = str(lcfg.get("base_url", "http://127.0.0.1:11434")).rstrip("/")
    extras = lcfg.get("fallback_base_urls") or [
        "http://127.0.0.1:11434",
        "http://localhost:11434",
    ]
    urls = [primary, *[str(u).rstrip("/") for u in extras]]
    wsl_ip = _wsl_ip()
    if wsl_ip:
        urls.append(f"http://{wsl_ip}:11434")
    # de-dupe, preserve order
    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def resolve_ollama_base_url(cfg: dict[str, Any], timeout: float = 3.0) -> str | None:
    """Return first reachable Ollama base URL, or None."""
    for base in _candidate_base_urls(cfg):
        try:
            r = requests.get(f"{base}/api/tags", timeout=timeout)
            if r.status_code == 200:
                return base
        except Exception:  # noqa: BLE001
            continue
    return None


def is_ollama_available(cfg: dict[str, Any], timeout: float = 3.0) -> bool:
    return resolve_ollama_base_url(cfg, timeout=timeout) is not None


def _chat_via_wsl(
    model: str,
    messages: list[dict[str, str]],
    options: dict[str, Any],
    timeout: float,
) -> dict[str, Any] | None:
    """Call Ollama chat API from inside WSL (works when Windows cannot reach 127.0.0.1)."""
    import shutil
    import subprocess
    import tempfile

    if not shutil.which("wsl"):
        return None

    def _to_wsl_path(win: str) -> str:
        drive = win[0].lower()
        return "/mnt/" + drive + win[2:].replace("\\", "/")

    body = {
        "model": model,
        "stream": False,
        "options": options,
        "messages": messages,
    }
    req_path: str | None = None
    resp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix="_req.json", delete=False
        ) as tmp:
            json.dump(body, tmp, ensure_ascii=False)
            req_path = tmp.name
        # Response file on Windows side; curl in WSL writes into it via /mnt/...
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", suffix="_resp.json", delete=False
        ) as tmp:
            resp_path = tmp.name

        wsl_req = _to_wsl_path(req_path)
        wsl_resp = _to_wsl_path(resp_path)
        # Write response to a file so Windows does not decode WSL stdout as cp1252.
        cmd = (
            f"curl -sS --max-time {int(timeout)} "
            f"-H 'Content-Type: application/json' "
            f"-d @{wsl_req} "
            f"-o {wsl_resp} "
            f"-w '%{{http_code}}' "
            f"http://127.0.0.1:11434/api/chat"
        )
        raw = subprocess.check_output(
            ["wsl", "-e", "bash", "-lc", cmd],
            timeout=timeout + 30,
            stderr=subprocess.PIPE,
        )
        http_code = raw.decode("utf-8", errors="replace").strip()
        text = Path(resp_path).read_text(encoding="utf-8")
        if not text.strip():
            logger.warning("WSL Ollama proxy empty body (http=%s)", http_code)
            return None
        if http_code and http_code != "200":
            logger.warning("WSL Ollama proxy HTTP %s: %s", http_code, text[:300])
            return None
        return json.loads(text)
    except Exception as exc:  # noqa: BLE001
        logger.warning("WSL Ollama proxy failed: %s", exc)
        return None
    finally:
        for p in (req_path, resp_path):
            if not p:
                continue
            try:
                Path(p).unlink(missing_ok=True)
            except Exception:  # noqa: BLE001
                pass


def _build_evidence_payload(insights_payload: dict[str, Any]) -> dict[str, Any]:
    """Compact evidence for the prompt (keep tokens under control)."""
    weather = insights_payload.get("weather") or {}
    location = insights_payload.get("location") or {}
    temporal = insights_payload.get("temporal") or {}
    behavior = insights_payload.get("behavior") or {}
    outlook = insights_payload.get("outlook") or {}
    drivers = insights_payload.get("drivers") or {}
    spatial_temporal = insights_payload.get("spatial_temporal") or {}
    time_of_day = insights_payload.get("time_of_day") or {}

    return {
        "findings": insights_payload.get("findings", [])[:30],
        "time_of_day": {
            "peak_hour": time_of_day.get("peak_hour"),
            "weekend_share": time_of_day.get("weekend_share"),
            "timestamp_role": time_of_day.get("timestamp_role"),
            "nocturnal_claim_valid": time_of_day.get("nocturnal_claim_valid"),
            "effort_weekday_only": time_of_day.get("effort_weekday_only"),
            "share_within_6h_after_sunset": time_of_day.get("share_within_6h_after_sunset"),
        },
        "temporal": {
            "n_records": temporal.get("n_records"),
            "date_min": temporal.get("date_min"),
            "date_max": temporal.get("date_max"),
            "peak_month": temporal.get("peak_month"),
            "trough_month": temporal.get("trough_month"),
            "trend_slope_per_month": temporal.get("trend_slope_per_month"),
            "trend_pvalue": temporal.get("trend_pvalue"),
            "recent_90d_daily_rate": temporal.get("recent_90d_daily_rate"),
            "recent_vs_prior_pct": temporal.get("recent_vs_prior_pct"),
            "annual": temporal.get("annual"),
        },
        "weather": {
            "daily_weather_capture_corr": weather.get("daily_weather_capture_corr"),
            "temp_regime": weather.get("temp_regime"),
            "temp_peak_bin": weather.get("temp_peak_bin"),
            "temp_trough_bin": weather.get("temp_trough_bin"),
            "temp_capture_corr_within_month": weather.get("temp_capture_corr_within_month"),
            "avg_captures_wet_days": weather.get("avg_captures_wet_days"),
            "avg_captures_dry_days": weather.get("avg_captures_dry_days"),
            "behavior_interpretations": weather.get("behavior_interpretations"),
            "landscape_by_temp_regime": weather.get("landscape_by_temp_regime"),
        },
        "location": {
            "top3_districts": location.get("top3_districts"),
            "top3_share": location.get("top3_share"),
            "district_hhi": location.get("district_hhi"),
            "dist_water_summary": location.get("dist_water_summary"),
            "dist_forest_summary": location.get("dist_forest_summary"),
            "dist_farm_summary": location.get("dist_farm_summary"),
            "ndvi_summary": location.get("ndvi_summary"),
            "habitat_suitability_median": location.get("habitat_suitability_median"),
        },
        "behavior": {
            "male_share": behavior.get("male_share"),
            "mean_weight_breeding": behavior.get("mean_weight_breeding"),
            "mean_weight_nonbreeding": behavior.get("mean_weight_nonbreeding"),
            "breeding_season_share": behavior.get("breeding_season_share"),
        },
        "spatial_temporal": {
            "n_dbscan_clusters": spatial_temporal.get("n_dbscan_clusters"),
            "yearly_centroids": spatial_temporal.get("yearly_centroids"),
            "top_districts_by_year": spatial_temporal.get("top_districts_by_year"),
        },
        "drivers": {
            "landscape_biometric_corr": drivers.get("landscape_biometric_corr"),
            "landscape_by_sex": drivers.get("landscape_by_sex"),
            "landscape_by_season": drivers.get("landscape_by_season"),
        },
        "outlook": {
            "method": outlook.get("method"),
            "high_risk_months": outlook.get("high_risk_months"),
            "forecast": outlook.get("forecast"),
        },
        "notes_for_model": [
            "breeding_season in this project = months Feb–May (config), not observed pregnancy.",
            "Capture hour is cage-check time unless nocturnal_claim_valid is true.",
            "Weekend zeros are municipal effort, not raccoon inactivity.",
            "Habitat RSF primary metric is spatially blocked GLM AUC, not RF random-split AUC.",
            "Trap coverage on the same years used to fit KDE is in-sample; use trap_prospective.csv.",
            "Many addresses geocode via Nominatim to town centroids — spatial precision varies.",
        ],
    }


def narrate_insights_with_ollama(
    insights_payload: dict[str, Any],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Call local Ollama chat API; return markdown narrative + metadata."""
    lcfg = _ollama_cfg(cfg)
    if not lcfg.get("enabled", True):
        return {
            "ok": False,
            "skipped": True,
            "reason": "llm.enabled=false in config",
            "markdown": "",
        }

    timeout = float(lcfg.get("timeout_seconds", 600))
    base = resolve_ollama_base_url(cfg, timeout=min(5.0, timeout))
    model = str(lcfg.get("model", "gemma3:12b-it-qat"))
    temperature = float(lcfg.get("temperature", 0.3))
    language = str(lcfg.get("language", "en"))  # en | ja | bilingual
    use_wsl_proxy = bool(lcfg.get("use_wsl_proxy", True))

    evidence = _build_evidence_payload(insights_payload)
    lang_instruction = {
        "en": "Write the entire response in clear English.",
        "ja": "Write the entire response in natural Japanese (日本語).",
        "bilingual": "Write each section first in Japanese, then a short English paraphrase.",
    }.get(language, "Write the entire response in clear English.")

    user_prompt = (
        f"{lang_instruction}\n\n"
        "EVIDENCE JSON (authoritative; do not contradict):\n"
        f"```json\n{json.dumps(evidence, ensure_ascii=False, indent=2, default=str)}\n```\n\n"
        "Produce the four Markdown sections now."
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    options = {
        "temperature": temperature,
        "num_predict": int(lcfg.get("num_predict", 1800)),
    }

    data: dict[str, Any] | None = None
    used_base = base or ""
    via = "http"

    if base:
        logger.info("Requesting Ollama narrative (%s @ %s)", model, base)
        try:
            r = requests.post(
                f"{base}/api/chat",
                json={"model": model, "stream": False, "options": options, "messages": messages},
                timeout=timeout,
            )
            r.raise_for_status()
            data = r.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Direct Ollama HTTP failed (%s); will try WSL proxy if enabled", exc)
            data = None

    if data is None and use_wsl_proxy:
        logger.info("Requesting Ollama narrative via WSL proxy (%s)", model)
        data = _chat_via_wsl(model, messages, options, timeout)
        via = "wsl_proxy"
        used_base = "wsl://127.0.0.1:11434"

    if data is None:
        msg = (
            "Ollama not reachable from Windows. WSL Ollama often binds only to "
            "127.0.0.1 inside Linux. Fix with either:\n"
            "  1) In WSL: OLLAMA_HOST=0.0.0.0:11434 ollama serve\n"
            "  2) Keep Ollama in WSL and rely on llm.use_wsl_proxy: true\n"
            f"Configured model: {model}"
        )
        logger.warning(msg)
        return {"ok": False, "skipped": True, "reason": msg, "markdown": ""}

    try:
        text = (data.get("message") or {}).get("content") or data.get("response") or ""
        if not str(text).strip():
            return {
                "ok": False,
                "skipped": False,
                "reason": "Empty Ollama response",
                "markdown": "",
                "raw": data,
            }
        return {
            "ok": True,
            "skipped": False,
            "model": model,
            "base_url": used_base,
            "via": via,
            "markdown": str(text).strip(),
            "evidence_keys": list(evidence.keys()),
        }
    except Exception as exc:  # noqa: BLE001
        logger.warning("Ollama narration failed: %s", exc)
        return {
            "ok": False,
            "skipped": False,
            "reason": str(exc),
            "markdown": "",
        }


def write_llm_insights_report(
    narrative: dict[str, Any],
    cfg: dict[str, Any],
    findings: list[str] | None = None,
) -> Path:
    """Write LLM narrative markdown (+ stub if skipped)."""
    reports = Path(cfg["paths"]["reports"])
    reports.mkdir(parents=True, exist_ok=True)
    out = reports / "insights_llm.md"

    if narrative.get("ok") and narrative.get("markdown"):
        header = [
            "# LLM-narrated insights (Ollama)",
            "",
            f"**Model:** `{narrative.get('model')}`",
            f"**Endpoint:** `{narrative.get('base_url')}`",
            "",
            "> Grounded on pipeline evidence JSON. Ecological context sentences are labeled in the text.",
            "",
            narrative["markdown"],
            "",
            "---",
            "",
            "## Source quantitative findings (unchanged)",
            "",
        ]
        for i, b in enumerate(findings or [], 1):
            header.append(f"{i}. {b}")
        header.append("")
        text = "\n".join(header)
    else:
        reason = narrative.get("reason") or "unknown"
        text = "\n".join(
            [
                "# LLM-narrated insights (Ollama)",
                "",
                "**Status:** not generated",
                f"**Reason:** {reason}",
                "",
                "### How to enable",
                "1. Install/start Ollama and run `ollama pull <model>`",
                "2. Set `llm.enabled: true` and `llm.model` in `config.yaml`",
                "3. Re-run: `python -m src.insights` or `python -m src.llm_insights`",
                "",
            ]
        )

    out.write_text(text, encoding="utf-8")
    html = (
        "<html><meta charset='utf-8'><body><pre style='font-family:ui-monospace,monospace;"
        "white-space:pre-wrap'>"
        + text.replace("<", "&lt;").replace(">", "&gt;")
        + "</pre></body></html>"
    )
    out.with_suffix(".html").write_text(html, encoding="utf-8")
    logger.info("Wrote LLM insights to %s", out)
    return out


def attach_llm_narrative(
    insights_payload: dict[str, Any],
    cfg: dict[str, Any],
) -> dict[str, Any]:
    """Narrate + write report; mutate payload with llm block."""
    narrative = narrate_insights_with_ollama(insights_payload, cfg)
    path = write_llm_insights_report(
        narrative, cfg, findings=insights_payload.get("findings")
    )
    insights_payload["llm"] = {
        "ok": narrative.get("ok"),
        "skipped": narrative.get("skipped"),
        "reason": narrative.get("reason"),
        "model": narrative.get("model"),
        "report_path": str(path),
        "markdown": narrative.get("markdown") or "",
    }
    # Persist updated summary JSON if tables path known
    tables = Path(cfg["paths"]["tables"])
    tables.mkdir(parents=True, exist_ok=True)
    summary_path = tables / "insights_summary.json"
    try:
        summary_path.write_text(
            json.dumps(insights_payload, indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not refresh insights_summary.json with LLM block: %s", exc)
    return insights_payload


def main() -> None:
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Narrate raccoon insights via Ollama")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument(
        "--summary",
        default="outputs/tables/insights_summary.json",
        help="Existing insights_summary.json from generate_insights",
    )
    args = parser.parse_args()

    if __package__ is None or __package__ == "":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

    from src.utils import load_config, setup_logging

    setup_logging()
    cfg = load_config(args.config)
    path = Path(args.summary)
    if not path.exists():
        raise SystemExit(f"Missing {path}; run `python -m src.insights` first.")
    payload = json.loads(path.read_text(encoding="utf-8"))
    attach_llm_narrative(payload, cfg)
    llm = payload.get("llm") or {}
    if llm.get("ok"):
        print(f"OK → {llm.get('report_path')}")
        print((llm.get("markdown") or "")[:800])
    else:
        print(f"SKIP/FAIL: {llm.get('reason')}")
        print(f"Stub written → {llm.get('report_path')}")


if __name__ == "__main__":
    main()
