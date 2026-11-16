const statusLabels = { pass: "Passed", fail: "Failed", review: "Needs review" };
const fileLabels = { match: "Matched", missing: "Missing", changed: "Changed", unreadable: "Unreadable" };

function setBadge(badge, status, label) {
  badge.className = `status status-${status}`;
  badge.textContent = label;
}

async function verifyEvidence(file, signal) {
  let response;
  try {
    response = await fetch("/api/evidence/verify", {
      method: "POST",
      headers: { Accept: "application/json", "Content-Type": "application/zip" },
      body: file,
      signal,
    });
  } catch {
    throw new Error("Could not reach the local validation app.");
  }
  const result = await response.json().catch(() => {
    throw new Error("The validation app returned an unreadable response.");
  });
  if (!response.ok) throw new Error(result.error || "The ZIP could not be verified.");
  return result;
}

export function openEvidenceVerifier() {
  const existing = document.getElementById("verify-evidence-dialog");
  if (existing?.open) return;
  existing?.remove();

  const dialog = document.createElement("dialog");
  dialog.id = "verify-evidence-dialog";
  dialog.setAttribute("aria-labelledby", "verify-evidence-title");
  dialog.innerHTML = `
    <header class="picker-header">
      <h2 id="verify-evidence-title">Verify evidence ZIP</h2>
      <button class="button button-text" id="verify-evidence-close" type="button">Close</button>
    </header>
    <form id="verify-evidence-form">
      <div class="verify-evidence-body">
        <div class="input-group">
          <label class="input-label" for="verify-evidence-file">Evidence ZIP</label>
          <input id="verify-evidence-file" type="file" accept=".zip,application/zip" aria-describedby="verify-evidence-help" required autofocus>
          <p id="verify-evidence-help" class="field-help">Checks the files against the manifest inside the ZIP.</p>
        </div>
        <p id="verify-evidence-feedback" class="feedback" role="status"></p>
        <section id="verify-evidence-results" aria-label="Evidence verification results" tabindex="-1" hidden>
          <dl class="check-list verify-evidence-summary">
            <dt>ZIP verification</dt><dd><span id="verify-evidence-status" class="status"></span></dd>
            <dt>Recorded validation</dt><dd><span id="verify-evidence-run-status" class="status"></span></dd>
            <dt>Contract</dt><dd id="verify-evidence-contract-id"></dd>
            <dt>Run ID</dt><dd id="verify-evidence-run-id"></dd>
          </dl>
          <h3>Files</h3>
          <ul id="verify-evidence-files"></ul>
        </section>
      </div>
      <footer class="picker-footer">
        <button class="button button-primary" id="verify-evidence-submit" type="submit" disabled>Verify ZIP</button>
      </footer>
    </form>`;

  const byId = (id) => dialog.querySelector(`#${id}`);
  const input = byId("verify-evidence-file");
  const submit = byId("verify-evidence-submit");
  const feedback = byId("verify-evidence-feedback");
  const results = byId("verify-evidence-results");
  const files = byId("verify-evidence-files");
  let pendingRequest = null;

  function message(text = "", error = false) {
    feedback.textContent = text;
    feedback.classList.toggle("is-error", error);
  }

  function displayResult(result) {
    setBadge(byId("verify-evidence-status"), result.status, statusLabels[result.status]);
    setBadge(byId("verify-evidence-run-status"), result.run_status, statusLabels[result.run_status]);
    byId("verify-evidence-contract-id").textContent = result.contract_id;
    byId("verify-evidence-run-id").textContent = result.run_id;
    const rows = result.files.map((file) => {
      const row = document.createElement("li");
      const name = document.createElement("span");
      const badge = document.createElement("span");
      name.textContent = file.name;
      setBadge(badge, file.status, fileLabels[file.code]);
      row.append(name, badge);
      return row;
    });
    files.replaceChildren(...rows);
    results.setAttribute("aria-label", `ZIP verification ${statusLabels[result.status].toLowerCase()}`);
    results.hidden = false;
    results.focus();
  }

  input.addEventListener("change", () => {
    const file = input.files[0];
    const invalid = file && !/\.zip$/i.test(file.name);
    results.hidden = true;
    message(invalid ? "Choose a .zip file." : "", Boolean(invalid));
    submit.disabled = !file || Boolean(invalid);
  });

  byId("verify-evidence-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    const file = input.files[0];
    pendingRequest = new AbortController();
    input.disabled = true;
    submit.disabled = true;
    results.hidden = true;
    message("Verifying the ZIP…");
    try {
      const result = await verifyEvidence(file, pendingRequest.signal);
      if (dialog.open) {
        message();
        displayResult(result);
      }
    } catch (error) {
      if (dialog.open) message(error.message, true);
    } finally {
      pendingRequest = null;
      input.disabled = false;
      submit.disabled = false;
    }
  });

  byId("verify-evidence-close").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    pendingRequest?.abort();
    dialog.remove();
  }, { once: true });
  document.body.append(dialog);
  dialog.showModal();
}
