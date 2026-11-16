import { renderBatchSummary } from "./batch_summary.js";

const resultLabels = { pass: "Pass", fail: "Fail", review: "Review" };

function shotRow(shot) {
  const row = document.createElement("li");
  row.className = "batch-row";
  row.innerHTML = `
    <label class="batch-shot">
      <input type="checkbox" name="batch-shot">
      <span>
        <strong class="batch-shot-name"></strong>
        <span class="batch-frames"></span>
      </span>
    </label>
    <div class="batch-result" hidden>
      <span class="status"></span>
      <button class="button button-text" type="button" hidden disabled>View result</button>
    </div>
    <p class="feedback is-error batch-error" hidden></p>`;

  row.querySelector(".batch-shot-name").textContent = shot.shot;
  row.querySelector(".batch-frames").textContent = shot.first_frame === shot.last_frame
    ? `Frame ${shot.first_frame}`
    : `Frames ${shot.first_frame}–${shot.last_frame}`;

  const input = row.querySelector("input");
  input.value = shot.shot;
  const badge = row.querySelector(".status");
  const result = row.querySelector(".batch-result");
  const error = row.querySelector(".batch-error");
  const view = row.querySelector("button");
  view.setAttribute("aria-label", `View result for ${shot.shot}`);
  return { shot, row, input, badge, result, error, view };
}

export function openBatchDialog({ profileName, fileName, deliveryLabel, shots, submit, showRun, onComplete }) {
  const existing = document.getElementById("batch-dialog");
  if (existing?.open) return;
  existing?.remove();

  const dialog = document.createElement("dialog");
  dialog.id = "batch-dialog";
  dialog.setAttribute("aria-labelledby", "batch-title");
  dialog.innerHTML = `
    <header class="batch-header">
      <h2 id="batch-title">Batch validation</h2>
      <button class="button button-text" id="batch-close" type="button" autofocus>Close</button>
    </header>
    <div class="batch-body">
      <dl class="batch-inputs">
        <dt>Show profile</dt><dd id="batch-profile"></dd>
        <dt>Shot list</dt><dd id="batch-file"></dd>
        <dt>Shared delivery folder</dt><dd id="batch-delivery"></dd>
      </dl>
      <fieldset class="batch-selection" id="batch-selection">
        <legend class="visually-hidden">Shots to validate</legend>
        <div class="batch-selection-actions">
          <button class="button button-secondary" id="batch-select-all" type="button">Select all</button>
          <button class="button button-text" id="batch-clear" type="button">Clear selection</button>
        </div>
        <ul id="batch-shots" aria-label="Shots"></ul>
      </fieldset>
    </div>
    <footer class="batch-footer">
      <div class="batch-progress">
        <p id="batch-progress" role="status" tabindex="-1"></p>
        <progress id="batch-progress-bar" aria-label="Batch progress" hidden></progress>
      </div>
      <button class="button button-primary" id="batch-start" type="button">Start validation</button>
      <button class="button button-secondary" id="batch-stop" type="button" hidden>Stop after current shot</button>
      <a class="button button-secondary" id="batch-download" download="upd-batch-summary.html" hidden>Download batch summary</a>
    </footer>`;

  dialog.querySelector("#batch-profile").textContent = profileName;
  dialog.querySelector("#batch-file").textContent = fileName;
  dialog.querySelector("#batch-delivery").textContent = deliveryLabel;

  const shotList = dialog.querySelector("#batch-shots");
  const rows = shots.map(shotRow);
  const fragment = document.createDocumentFragment();
  rows.forEach(({ row }) => fragment.append(row));
  shotList.append(fragment);

  const selectAll = dialog.querySelector("#batch-select-all");
  const clear = dialog.querySelector("#batch-clear");
  const selection = dialog.querySelector("#batch-selection");
  const start = dialog.querySelector("#batch-start");
  const stop = dialog.querySelector("#batch-stop");
  const close = dialog.querySelector("#batch-close");
  const download = dialog.querySelector("#batch-download");
  const progress = dialog.querySelector("#batch-progress");
  const progressBar = dialog.querySelector("#batch-progress-bar");
  let running = false;
  let stopRequested = false;
  let progressText = "";

  function updateSelection() {
    const count = rows.filter(({ input }) => input.checked).length;
    selectAll.disabled = count === rows.length;
    clear.disabled = start.disabled = count === 0;
    progress.textContent = `${count} of ${rows.length} selected`;
  }

  function checkAll(checked) {
    rows.forEach(({ input }) => { input.checked = checked; });
    updateSelection();
    (checked ? clear : selectAll).focus();
  }

  selectAll.addEventListener("click", () => checkAll(true));
  clear.addEventListener("click", () => checkAll(false));
  shotList.addEventListener("change", updateSelection);
  close.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => {
    if (running) event.preventDefault();
  });
  dialog.addEventListener("close", () => {
    if (download.hasAttribute("href")) URL.revokeObjectURL(download.href);
    dialog.remove();
  }, { once: true });
  stop.addEventListener("click", () => {
    stopRequested = true;
    stop.disabled = true;
    progress.textContent = `${progressText} The batch will stop after this shot.`;
    progress.focus();
  });

  start.addEventListener("click", async () => {
    const selected = rows.filter(({ input }) => input.checked);
    if (running || selected.length === 0) return;

    running = true;
    close.disabled = true;
    selection.disabled = true;
    selection.querySelector(".batch-selection-actions").hidden = true;
    start.hidden = true;
    stop.hidden = false;
    progressBar.hidden = false;
    progressBar.max = selected.length;
    progressBar.value = 0;
    stop.focus();

    rows.forEach(({ row, input, badge, result }) => {
      row.hidden = !input.checked;
      badge.textContent = "Queued";
      result.hidden = false;
    });

    let processed = 0;
    const summaryRows = [];
    const outcomes = { Pass: 0, Fail: 0, Review: 0, "Request error": 0 };
    for (const { shot, badge, error, view } of selected) {
      const summary = { ...shot, status: "Not started", runId: null, error: null };
      summaryRows.push(summary);
      if (stopRequested) {
        badge.textContent = summary.status;
        continue;
      }

      badge.textContent = "Validating";
      progressText = `${processed} of ${selected.length} processed. Validating ${shot.shot}.`;
      progress.textContent = progressText;

      try {
        const run = await submit(shot.shot);
        const result = resultLabels[run.report.status];
        summary.status = result;
        summary.runId = run.id;
        outcomes[result] += 1;
        badge.textContent = result;
        badge.classList.add(`status-${run.report.status}`);
        view.hidden = false;
        view.addEventListener("click", () => {
          dialog.close();
          showRun(run.id);
        });
      } catch (failure) {
        summary.status = "Request error";
        summary.error = failure.message;
        outcomes["Request error"] += 1;
        badge.textContent = summary.status;
        badge.classList.add("status-fail");
        error.textContent = failure.message;
        error.hidden = false;
      }
      processed += 1;
      progressBar.value = processed;
    }

    running = false;
    close.disabled = false;
    selection.disabled = false;
    selected.forEach(({ input, view }) => {
      input.disabled = true;
      view.disabled = view.hidden;
    });
    const completed = processed === selected.length;
    const disposition = completed ? "Batch complete" : "Batch stopped";
    const counts = Object.entries(outcomes)
      .filter(([, count]) => count > 0)
      .map(([label, count]) => `${label} ${count}`);
    progress.textContent = `${disposition}. ${processed} of ${selected.length} processed. ${counts.join(" · ")}`;
    if (document.activeElement === stop || document.activeElement === progress) close.focus();
    stop.hidden = true;
    const html = renderBatchSummary({ profileName, fileName, deliveryLabel, completed, rows: summaryRows });
    download.href = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" }));
    download.hidden = false;
    await onComplete();
  });

  updateSelection();
  document.body.append(dialog);
  dialog.showModal();
}
