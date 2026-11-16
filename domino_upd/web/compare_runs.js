const statusNames = { pass: "Passed", fail: "Failed", review: "Needs review" };
const checkNames = {
  match: "Matches requirements",
  sha256_mismatch: "Checksum mismatch",
  header_mismatch: "EXR header mismatch",
  missing: "Missing",
  linked_path: "Symbolic link or reparse point",
  wrong_path_type: "Wrong path type",
  unreadable: "Unreadable path",
  exr_unreadable: "Unreadable EXR header",
  exr_reader_unavailable: "OpenEXR reader unavailable",
  unsupported_exr: "Unsupported EXR format",
};
const dates = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

function node(tag, text, className = "") {
  const element = document.createElement(tag);
  element.className = className;
  element.textContent = text;
  return element;
}

function folderLabel(path) {
  return path === "" || path === "." ? "Workspace root" : path;
}

function checkLabel(code) {
  if (!code) return "";
  return Object.hasOwn(checkNames, code) ? checkNames[code] : code.replaceAll("_", " ");
}

function populateIssues(section, label, issues) {
  const heading = node("h3", label);
  heading.append(" ", node("span", `(${issues.length})`, "count"));
  section.replaceChildren(heading);
  if (!issues.length) return;

  const list = document.createElement("ul");
  for (const issue of issues) {
    const previous = checkLabel(issue.previous_code);
    const current = checkLabel(issue.current_code);
    const change = previous && current && previous !== current ? `${previous} → ${current}` : current || previous;
    const row = document.createElement("li");
    row.append(node("span", issue.path, "compare-runs-path"), node("span", change, "muted"));
    list.append(row);
  }
  section.append(list);
}

async function compareRuns(current, previous, signal) {
  const query = new URLSearchParams({ previous });
  let response;
  try {
    response = await fetch(`/api/runs/${encodeURIComponent(current)}/compare?${query}`, {
      headers: { Accept: "application/json" },
      signal,
    });
  } catch {
    throw new Error("Could not reach the local validation app.");
  }
  const result = await response.json().catch(() => {
    throw new Error("The validation app returned an unreadable response.");
  });
  if (!response.ok) throw new Error(result.error || "The saved runs could not be compared.");
  return result;
}

export function openRunComparison({ current, candidates, showRun }) {
  const existing = document.getElementById("compare-runs-dialog");
  if (existing?.open) return;
  existing?.remove();

  const dialog = document.createElement("dialog");
  dialog.id = "compare-runs-dialog";
  dialog.setAttribute("aria-labelledby", "compare-runs-title");
  dialog.innerHTML = `
    <header class="picker-header">
      <h2 id="compare-runs-title">Compare saved runs</h2>
      <button class="button button-text" id="compare-runs-close" type="button">Close</button>
    </header>
    <div class="compare-runs-body">
      <form id="compare-runs-form">
        <div class="input-group">
          <label class="input-label" for="compare-runs-previous">Earlier run</label>
          <select id="compare-runs-previous" required autofocus></select>
        </div>
        <button class="button button-primary" id="compare-runs-submit" type="submit" disabled>Compare</button>
      </form>
      <p id="compare-runs-feedback" class="feedback" role="status"></p>
      <section id="compare-runs-results" aria-label="Comparison results" tabindex="-1" hidden>
        <p id="compare-runs-checked" class="field-help"></p>
        <div class="compare-runs-pair">
          <div id="compare-runs-earlier-summary" class="compare-runs-summary">
            <h3>Earlier run</h3>
            <p class="compare-runs-folder"></p>
            <span class="status"></span>
            <button class="button button-text" id="compare-runs-open-previous" type="button">Open earlier result</button>
          </div>
          <div id="compare-runs-current-summary" class="compare-runs-summary">
            <h3>Current run</h3>
            <p class="compare-runs-folder"></p>
            <span class="status"></span>
            <button class="button button-text" id="compare-runs-open-current" type="button">Open current result</button>
          </div>
        </div>
        <section id="compare-runs-resolved" class="compare-runs-issues"></section>
        <section id="compare-runs-remaining" class="compare-runs-issues"></section>
        <section id="compare-runs-new" class="compare-runs-issues"></section>
        <a class="button button-secondary" id="compare-runs-download" download>Download comparison HTML</a>
      </section>
    </div>`;

  const byId = (id) => dialog.querySelector(`#${id}`);
  const select = byId("compare-runs-previous");
  const submit = byId("compare-runs-submit");
  const feedback = byId("compare-runs-feedback");
  const results = byId("compare-runs-results");
  let pending = null;

  select.append(new Option("Choose an earlier run", ""));
  for (const run of candidates) {
    const date = dates.format(new Date(run.created_at));
    select.append(new Option(`${date} · ${folderLabel(run.delivery_path)} · ${statusNames[run.status]}`, run.id));
  }

  function message(text = "", error = false) {
    feedback.textContent = text;
    feedback.classList.toggle("is-error", error);
  }

  function displaySummary(id, run) {
    const card = byId(id);
    card.querySelector(".compare-runs-folder").textContent = folderLabel(run.delivery_path);
    const badge = card.querySelector(".status");
    badge.className = `status status-${run.status}`;
    badge.textContent = statusNames[run.status];
    card.querySelector("button").dataset.runId = run.id;
  }

  function displayComparison(result) {
    const { checked } = result;
    byId("compare-runs-checked").textContent = `${checked} ${checked === 1 ? "check" : "checks"} compared`;
    displaySummary("compare-runs-earlier-summary", result.previous);
    displaySummary("compare-runs-current-summary", result.current);
    populateIssues(byId("compare-runs-resolved"), "Resolved", result.resolved);
    populateIssues(byId("compare-runs-remaining"), "Remaining", result.remaining);
    populateIssues(byId("compare-runs-new"), "New issues", result.new_issues);
    const query = new URLSearchParams({ previous: result.previous.id });
    byId("compare-runs-download").href = `/api/runs/${encodeURIComponent(result.current.id)}/compare-html?${query}`;
    results.hidden = false;
    results.focus();
  }

  select.addEventListener("change", () => {
    submit.disabled = !select.value;
    results.hidden = true;
    message();
  });
  byId("compare-runs-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    pending = new AbortController();
    select.disabled = true;
    submit.disabled = true;
    results.hidden = true;
    message("Comparing saved runs…");
    try {
      const result = await compareRuns(current.id, select.value, pending.signal);
      if (dialog.open) {
        message();
        displayComparison(result);
      }
    } catch (error) {
      if (dialog.open) message(error.message, true);
    } finally {
      pending = null;
      select.disabled = false;
      submit.disabled = false;
    }
  });

  for (const id of ["compare-runs-open-previous", "compare-runs-open-current"]) {
    byId(id).addEventListener("click", (event) => {
      const { runId } = event.currentTarget.dataset;
      dialog.close();
      showRun(runId);
    });
  }
  byId("compare-runs-close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    pending?.abort();
    dialog.remove();
  }, { once: true });
  document.body.append(dialog);
  dialog.showModal();
}
