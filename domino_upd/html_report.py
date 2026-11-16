"""Render saved conformance evidence as a standalone HTML document."""

from html import escape
import json


_STATUSES = {"pass": "Pass", "fail": "Fail", "review": "Review"}


def _field(record, name, kind, location, *, nullable=False):
    if type(record) is not dict:
        raise ValueError(f"{location} must be an object")
    if name not in record:
        raise ValueError(f"{location}.{name} is required")
    value = record[name]
    if type(value) is not kind and not (nullable and value is None):
        raise ValueError(f"{location}.{name} has an invalid type")
    return value


def _text(value):
    # JSON can contain lone escaped surrogates that cannot be written as UTF-8.
    return escape(value.encode("utf-8", "backslashreplace").decode("utf-8"))


def _status(record, location):
    status = _field(record, "status", str, location)
    if status not in _STATUSES:
        raise ValueError(f"{location}.status must be pass, fail, or review")
    return f'<strong class="{status}">{_STATUSES[status]}</strong>'


def _detail(value):
    if value is None:
        return '<span class="muted">Unavailable</span>'
    return f"<code>{_text(value)}</code>"


def _metadata(value):
    if value is None:
        return _detail(None)
    return f"<pre>{_text(json.dumps(value, indent=2, sort_keys=True))}</pre>"


def _row(*cells):
    return "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def _table(caption, headings, rows):
    headers = "".join(f'<th scope="col">{heading}</th>' for heading in headings)
    return (
        f"<table><caption>{caption}</caption><thead><tr>{headers}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def _artifacts(report):
    rows = []
    for index, artifact in enumerate(_field(report, "artifacts", list, "report")):
        location = f"report.artifacts[{index}]"
        path = _field(artifact, "path", str, location)
        code = _field(artifact, "code", str, location)
        expected = _field(artifact, "expected_sha256", str, location)
        observed = _field(artifact, "observed_sha256", str, location, nullable=True)
        rows.append(_row(_detail(path), _status(artifact, location), _detail(code),
                         _detail(expected), _detail(observed)))
    if not rows:
        return "<p>No file artifacts.</p>"
    return _table("File integrity evidence",
                  ("Path", "Status", "Code", "Expected SHA-256", "Observed SHA-256"), rows)


def _sequence(sequence, location):
    pattern = _field(sequence, "pattern", str, location)
    status = _status(sequence, location)
    dependencies = _field(sequence, "dependencies", list, location)
    if any(type(dependency) is not str for dependency in dependencies):
        raise ValueError(f"{location}.dependencies must contain strings")
    dependency_evidence = "<p>No dependencies declared.</p>"
    if dependencies:
        items = "".join(f"<li>{_detail(dependency)}</li>" for dependency in dependencies)
        dependency_evidence = f"<p>Dependencies</p><ul>{items}</ul>"

    rows = []
    for index, frame in enumerate(_field(sequence, "frames", list, location)):
        frame_location = f"{location}.frames[{index}]"
        number = _field(frame, "frame", int, frame_location)
        path = _field(frame, "path", str, frame_location)
        code = _field(frame, "code", str, frame_location)
        expected = _field(frame, "expected", dict, frame_location)
        observed = _field(frame, "observed", dict, frame_location, nullable=True)
        rows.append(_row(str(number), _detail(path), _status(frame, frame_location),
                         _detail(code), _metadata(expected), _metadata(observed)))
    frames = _table("Frame evidence", ("Frame", "Path", "Status", "Code", "Expected",
                                      "Observed"), rows) if rows else "<p>No frame evidence.</p>"
    return (f"<section><h3>{_detail(pattern)}</h3><p>Status {status}</p>"
            f"{dependency_evidence}{frames}</section>")


def _delivery_body(report: dict) -> str:
    version = _field(report, "report_version", str, "report")
    if version not in ("0.1", "0.2"):
        raise ValueError(f"unsupported report_version {version!r}")
    contract_version = _field(report, "contract_version", str, "report")
    contract_id = _field(report, "contract_id", str, "report")
    status = _status(report, "report")
    artifacts = _artifacts(report)
    sequences = ""
    if version == "0.2":
        evidence = "".join(
            _sequence(sequence, f"report.sequences[{index}]")
            for index, sequence in enumerate(_field(report, "sequences", list, "report"))
        )
        sequences = f"<h2>Sequences</h2>{evidence or '<p>No sequences.</p>'}"

    return f"""<dl>
<dt>Contract ID</dt><dd>{_detail(contract_id)}</dd>
<dt>Contract version</dt><dd>{_detail(contract_version)}</dd>
<dt>Report version</dt><dd>{_detail(version)}</dd>
<dt>Overall status</dt><dd>{status}</dd>
</dl>
<h2>Artifacts</h2>
{artifacts}
{sequences}
"""


def _bagit_body(report: dict) -> str:
    version = _field(report, "handoff_report_version", str, "report")
    if version != "0.1":
        raise ValueError(f"unsupported handoff_report_version {version!r}")
    contract_id = _field(report, "contract_id", str, "report")
    handoff_status = _status(report, "report")
    package = _field(report, "package", dict, "report")
    package_status = _status(package, "package")
    manifests = _field(package, "payload_manifests", list, "package")
    if any(type(name) is not str for name in manifests):
        raise ValueError("package.payload_manifests must contain filenames")
    fields = [
        ("Check code", _field(package, "code", str, "package")),
        ("BagIt version", _field(package, "bagit_version", str, "package", nullable=True)),
        ("Validator version", _field(package, "validator_version", str, "package", nullable=True)),
        ("Payload manifests", ", ".join(manifests)),
        ("Manifest SHA-256", _field(package, "payload_manifest_sha256", str, "package", nullable=True)),
        ("Diagnostic", _field(package, "diagnostic", str, "package", nullable=True)),
    ]
    evidence = "".join(f"<dt>{label}</dt><dd>{_detail(value)}</dd>" for label, value in fields if value)
    delivery = _field(report, "delivery", dict, "report", nullable=True)
    delivery_body = (
        _delivery_body(delivery) if delivery is not None
        else "<p>Delivery checks begin after the package passes.</p>"
    )
    return f"""<dl>
<dt>Contract ID</dt><dd>{_detail(contract_id)}</dd>
<dt>Handoff report version</dt><dd>{_detail(version)}</dd>
<dt>Overall status</dt><dd>{handoff_status}</dd>
</dl>
<h2>Package integrity</h2>
<dl><dt>Package status</dt><dd>{package_status}</dd>{evidence}</dl>
<h2>Delivery validation</h2>
{delivery_body}
"""


def _html_document(title: str, body: str) -> str:
    """Wrap a report body in the shared standalone report shell."""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
  body {{ background: #f7f8fa; color: #18212d; font: 1rem/1.5 system-ui, sans-serif; margin: 0; }}
  main {{ max-width: 84rem; margin: auto; padding: 1rem; }}
  dt {{ font-weight: 600; }}
  dd {{ margin: 0 0 .5rem; overflow-wrap: anywhere; }}
  table {{ background: white; border-collapse: collapse; width: 100%; table-layout: fixed; }}
  caption {{ text-align: left; padding: .5rem 0; }}
  th, td {{ border: 1px solid #c8d0d8; padding: .45rem; text-align: left;
            vertical-align: top; overflow-wrap: anywhere; }}
  th {{ background: #e9edf2; }}
  pre {{ margin: 0; white-space: pre-wrap; }}
  .pass {{ color: #155b38; }}
  .fail {{ color: #95262c; }}
  .review {{ color: #72500d; }}
  .muted {{ color: #475567; }}
</style>
</head>
<body>
<main>
<h1>{title}</h1>
{body}
</main>
</body>
</html>
"""


def _comparison_summary(summary: dict, location: str) -> str:
    run_id = _field(summary, "id", str, location)
    delivery_path = _field(summary, "delivery_path", str, location)
    status = _status(summary, location)
    return f"""<section><h2>{location.title()} run</h2><dl>
<dt>Run ID</dt><dd>{_detail(run_id)}</dd>
<dt>Status</dt><dd>{status}</dd>
<dt>Delivery folder</dt><dd>{_detail(delivery_path)}</dd>
</dl></section>"""


def _comparison_group(comparison: dict, name: str, label: str) -> str:
    items = _field(comparison, name, list, "comparison")
    rows = []
    for index, issue in enumerate(items):
        location = f"comparison.{name}[{index}]"
        path = _field(issue, "path", str, location)
        previous_code = _field(issue, "previous_code", str, location)
        current_code = _field(issue, "current_code", str, location)
        rows.append(_row(_detail(path), _detail(previous_code), _detail(current_code)))
    if not rows:
        return f"<section><h2>{label} (0)</h2><p>No issues in this group.</p></section>"
    table = _table(label, ("Path", "Earlier code", "Current code"), rows)
    return f"<section><h2>{label} ({len(rows)})</h2>{table}</section>"


def _comparison_body(comparison: dict) -> str:
    if type(comparison) is not dict:
        raise ValueError("comparison must be an object")
    previous = _field(comparison, "previous", dict, "comparison")
    current = _field(comparison, "current", dict, "comparison")
    checked = _field(comparison, "checked", int, "comparison")
    if checked < 0:
        raise ValueError("comparison.checked must not be negative")
    check_label = "check" if checked == 1 else "checks"
    return f"""<p>{checked} {check_label} compared.</p>
{_comparison_summary(previous, "Earlier")}
{_comparison_summary(current, "Current")}
{_comparison_group(comparison, "resolved", "Resolved")}
{_comparison_group(comparison, "remaining", "Remaining")}
{_comparison_group(comparison, "new_issues", "New issues")}
"""


def render_html(report: dict) -> str:
    """Render saved delivery or BagIt evidence, or raise ValueError for malformed evidence."""
    if isinstance(report, dict) and "handoff_report_version" in report:
        body = _bagit_body(report)
    else:
        body = _delivery_body(report)
    return _html_document("Delivery conformance report", body)


def render_comparison_html(comparison: dict) -> str:
    """Render a saved-run comparison as a standalone HTML document."""
    body = _comparison_body(comparison)
    return _html_document("Redelivery comparison", body)
