const outcomeClasses = new Map([
  ["Pass", "pass"],
  ["Fail", "fail"],
  ["Review", "review"],
  ["Request error", "request-error"],
  ["Not started", "not-started"],
]);

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function frameRange(row) {
  return row.first_frame === row.last_frame
    ? `Frame ${row.first_frame}`
    : `Frames ${row.first_frame}–${row.last_frame}`;
}

export function renderBatchSummary({ profileName, fileName, deliveryLabel, completed, rows }) {
  const counts = new Map([...outcomeClasses.keys()].map(outcome => [outcome, 0]));
  for (const row of rows) {
    counts.set(row.status, counts.get(row.status) + 1);
  }

  const summary = [...counts]
    .filter(([, count]) => count > 0)
    .map(([outcome, count]) => `<li><strong>${count}</strong> ${escapeHtml(outcome)}</li>`)
    .join("");
  const tableRows = rows.map((row) => {
    const detail = row.error
      ? `<span class="detail-error">${escapeHtml(row.error)}</span>`
      : row.runId != null
        ? `<code>${escapeHtml(row.runId)}</code>`
        : '<span class="muted">—</span>';
    return `<tr>
      <th scope="row">${escapeHtml(row.shot)}</th>
      <td>${escapeHtml(frameRange(row))}</td>
      <td><span class="badge badge-${outcomeClasses.get(row.status)}">${escapeHtml(row.status)}</span></td>
      <td>${detail}</td>
    </tr>`;
  }).join("\n");

  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Batch validation summary</title>
  <style>
    :root { color-scheme: light; font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #18212b; background: #f3f5f7; }
    * { box-sizing: border-box; }
    body { margin: 0; padding: clamp(1rem, 4vw, 3rem); }
    main { max-width: 1000px; margin: 0 auto; padding: clamp(1.25rem, 4vw, 2.5rem); background: #fff; border: 1px solid #dce2e8; border-radius: 14px; box-shadow: 0 8px 28px rgb(24 33 43 / 7%); }
    header { display: flex; align-items: flex-start; justify-content: space-between; gap: 1rem; border-bottom: 1px solid #e5e9ed; padding-bottom: 1.25rem; }
    h1 { margin: 0; font-size: clamp(1.5rem, 4vw, 2rem); letter-spacing: -.025em; }
    .completion { flex: 0 0 auto; padding: .4rem .7rem; border-radius: 999px; background: ${completed ? "#e5f5ec" : "#fff3d6"}; color: ${completed ? "#17683a" : "#805600"}; font-size: .85rem; font-weight: 700; }
    .metadata { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 1rem; margin: 1.5rem 0; }
    .metadata div { min-width: 0; padding: .9rem 1rem; background: #f7f9fa; border-radius: 8px; }
    dt { color: #596775; font-size: .78rem; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; }
    dd { margin: .35rem 0 0; overflow-wrap: anywhere; font-weight: 600; }
    h2 { margin: 1.7rem 0 .7rem; font-size: 1.1rem; }
    .totals { display: flex; flex-wrap: wrap; gap: .5rem; margin: 0; padding: 0; list-style: none; }
    .totals li { padding: .45rem .7rem; border: 1px solid #e0e5e9; border-radius: 7px; color: #43515e; font-size: .9rem; }
    .totals strong { color: #18212b; }
    .table-wrap { overflow-x: auto; border: 1px solid #e0e5e9; border-radius: 8px; }
    table { width: 100%; border-collapse: collapse; text-align: left; }
    th, td { padding: .8rem .9rem; border-bottom: 1px solid #e8ecef; vertical-align: top; }
    thead th { background: #f7f9fa; color: #596775; font-size: .75rem; letter-spacing: .04em; text-transform: uppercase; }
    tbody tr:last-child th, tbody tr:last-child td { border-bottom: 0; }
    tbody th { font-weight: 650; }
    code { font-size: .85rem; overflow-wrap: anywhere; }
    .badge { display: inline-block; padding: .25rem .55rem; border-radius: 999px; font-size: .82rem; font-weight: 700; white-space: nowrap; }
    .badge-pass { background: #e5f5ec; color: #17683a; }
    .badge-fail, .badge-request-error { background: #fde9e7; color: #9d2d25; }
    .badge-review { background: #fff3d6; color: #805600; }
    .badge-not-started { background: #edf0f3; color: #52606d; }
    .detail-error { color: #8e2e27; overflow-wrap: anywhere; }
    .muted { color: #7b8791; }
    @media (max-width: 650px) {
      body { padding: .5rem; }
      main { padding: 1rem; border-radius: 9px; }
      header { flex-direction: column; }
      .metadata { grid-template-columns: 1fr; gap: .5rem; }
      th, td { padding: .65rem .55rem; }
    }
    @media print {
      :root { background: #fff; }
      body { padding: 0; }
      main { max-width: none; padding: 0; border: 0; border-radius: 0; box-shadow: none; }
      .table-wrap { overflow: visible; }
      tr { break-inside: avoid; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Batch validation summary</h1>
      <span class="completion">${completed ? "Batch complete" : "Batch stopped"}</span>
    </header>
    <dl class="metadata">
      <div><dt>Show profile</dt><dd>${escapeHtml(profileName)}</dd></div>
      <div><dt>Shot list</dt><dd>${escapeHtml(fileName)}</dd></div>
      <div><dt>Delivery folder</dt><dd>${escapeHtml(deliveryLabel)}</dd></div>
    </dl>
    <section aria-labelledby="outcomes-heading">
      <h2 id="outcomes-heading">Outcomes</h2>
      <ul class="totals">${summary}</ul>
    </section>
    <section aria-labelledby="shots-heading">
      <h2 id="shots-heading">Shot results</h2>
      <div class="table-wrap">
        <table>
          <thead><tr><th scope="col">Shot</th><th scope="col">Frame range</th><th scope="col">Outcome</th><th scope="col">Run ID or detail</th></tr></thead>
          <tbody>${tableRows}</tbody>
        </table>
      </div>
    </section>
  </main>
</body>
</html>`;
}
