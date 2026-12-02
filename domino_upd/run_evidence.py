"""Download the evidence already stored for a browser validation run."""

import hashlib
from html import escape
from io import BytesIO
import json
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .html_report import render_html


def json_bytes(value: dict) -> bytes:
    return json.dumps(value, indent=2).encode("utf-8")


def saved_requirements(record: dict) -> bytes | None:
    if "contract" in record:
        return json_bytes(record["contract"])
    if "requirements_text" in record:
        return record["requirements_text"].encode("utf-8")
    return None


def render_run_html(record: dict) -> str:
    content = render_html(record["report"])
    context = record.get("integration_context")
    if not context:
        return content
    rows = "".join(f"<tr><th>{escape(key.replace('_', ' '))}</th><td>{escape(str(value))}</td></tr>"
                   for key, value in context.items())
    section = ("<section><h2>Recorded DCC source</h2>"
               "<p>Source details supplied by the DCC integration. Delivery findings come from the receiver validation.</p>"
               f"<table>{rows}</table></section>")
    return content.replace("</body>", section + "</body>")


def build_evidence_bundle(record: dict) -> bytes:
    report = record["report"]
    files = {
        "report.json": json_bytes(report),
        "report.html": render_run_html(record).encode("utf-8"),
    }
    requirements = saved_requirements(record)
    if requirements is not None:
        files["requirements.json"] = requirements
    inputs = {
        key: record[key]
        for key in ("contract_path", "delivery_path", "profile_id", "profile_name", "shot", "shot_source", "integration_context")
        if key in record
    }
    manifest = {
        "evidence_bundle_version": "0.1",
        "run_id": record["id"],
        "created_at": record["created_at"],
        "contract_id": report["contract_id"],
        "status": report["status"],
        "inputs": inputs,
        "files": [
            {"name": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            for name, content in files.items()
        ],
    }
    archive = BytesIO()
    with ZipFile(archive, "w") as bundle:
        bundle.writestr(ZipInfo("manifest.json"), json_bytes(manifest), compress_type=ZIP_DEFLATED)
        for name, content in files.items():
            bundle.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    return archive.getvalue()
