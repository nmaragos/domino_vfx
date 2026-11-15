"use strict";

const byId = (id) => document.getElementById(id);
const setupForm = byId("setup-form");
const sampleButton = byId("load-sample");
const requirementsButton = byId("choose-requirements");
const deliveryButton = byId("choose-delivery");
const runButton = byId("run");
const setupFeedback = byId("setup-feedback");
const historyList = byId("history-list");
const historyState = byId("history-state");
const reportTitle = byId("report-title");
const reportContent = byId("report-content");
const reportFeedback = byId("report-feedback");
const downloadReport = byId("download-report");
const picker = byId("picker");
const pickerTitle = byId("picker-title");
const pickerUp = byId("picker-up");
const pickerPath = byId("picker-path");
const pickerList = byId("picker-list");
const pickerSelect = byId("picker-select");
const pickerFeedback = byId("picker-feedback");

const statusNames = { pass: "Passed", fail: "Failed", review: "Needs review" };
const evidenceNotes = {
  match: "The observed values match the requirements.",
  sha256_mismatch: "The file checksum differs from the expected checksum.",
  header_mismatch: "The EXR header differs from the requirements.",
  missing: "The required path could not be found.",
  linked_path: "The required path contains a symbolic link or reparse point.",
  wrong_path_type: "A required file or folder has the wrong type.",
  unreadable: "The validator could not read the required path.",
  exr_unreadable: "The validator could not read the EXR header.",
  exr_reader_unavailable: "The OpenEXR reader is unavailable.",
  unsupported_exr: "The validator supports single-part scanline EXR files.",
};
const dateFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

let requirementsPath = null;
let deliveryPath = null;
let running = false;
let displayedRun = null;
let reportRequest = 0;
let historyRequest = 0;
let pickerMode = null;
let browseRequest = 0;
let currentFolder = null;
let selectedFile = null;

function element(tag, className = "", content = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = content;
  return node;
}

function feedback(node, message = "", error = false) {
  node.textContent = message;
  node.classList.toggle("is-error", error);
}

async function request(url, options) {
  let response;
  try {
    response = await fetch(url, {
      ...options,
      headers: { Accept: "application/json", ...options?.headers },
    });
  } catch {
    throw new Error("Could not reach the local validation app.");
  }
  const data = await response.json().catch(() => {
    throw new Error("The validation app returned an unreadable response.");
  });
  if (!response.ok) {
    throw new Error(data.error || "The request could not be completed.");
  }
  return data;
}

function displayPath(path) {
  return path === "" || path === "." ? "Workspace root" : path;
}

function folderOf(path) {
  const separator = path.lastIndexOf("/");
  return separator < 0 ? "" : path.slice(0, separator);
}

function showPath(id, path, placeholder) {
  const field = byId(id);
  field.textContent = path === null ? placeholder : displayPath(path);
  field.classList.toggle("muted", path === null);
}

function updateSetup() {
  showPath("requirements-path", requirementsPath, "Choose a JSON file");
  showPath("delivery-path", deliveryPath, "Choose a folder");
  runButton.disabled = running || requirementsPath === null || deliveryPath === null;
  runButton.textContent = running ? "Validating…" : "Run validation";
  for (const button of [sampleButton, requirementsButton, deliveryButton]) {
    button.disabled = running;
  }
}

function updatePickerSelection() {
  pickerSelect.disabled = pickerMode === "folder" ? currentFolder === null : selectedFile === null;
}

function pickerEntry(entry) {
  const item = element("li");
  const button = element("button", "picker-entry");
  const icon = element("span", `entry-icon ${entry.kind}`);
  icon.setAttribute("aria-hidden", "true");
  button.type = "button";
  button.append(icon, element("span", "", entry.name));
  if (entry.kind === "directory") {
    button.setAttribute("aria-label", `Open folder ${entry.name}`);
    button.addEventListener("click", () => browse(entry.path, true));
  } else {
    button.setAttribute("aria-pressed", String(entry.path === selectedFile));
    button.addEventListener("click", () => {
      pickerList.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
      selectedFile = entry.path;
      button.setAttribute("aria-pressed", "true");
      updatePickerSelection();
    });
  }
  item.append(button);
  return item;
}

async function browse(path, moveFocus = false, preferredFile = null) {
  const token = ++browseRequest;
  currentFolder = null;
  selectedFile = null;
  pickerPath.textContent = displayPath(path);
  pickerList.replaceChildren();
  pickerUp.disabled = true;
  updatePickerSelection();
  feedback(pickerFeedback, "Loading folder…");

  try {
    const listing = await request(`/api/browse?${new URLSearchParams({ path })}`);
    if (token !== browseRequest || !picker.open) return;
    currentFolder = listing.path;
    pickerPath.textContent = displayPath(currentFolder);
    const entries = listing.entries.filter((entry) => pickerMode === "file" || entry.kind === "directory");
    if (entries.some((entry) => entry.path === preferredFile && entry.kind === "file")) {
      selectedFile = preferredFile;
    }
    pickerList.append(...entries.map(pickerEntry));
    const emptyMessage = pickerMode === "folder" ? "No subfolders here." : "No folders or JSON files here.";
    feedback(pickerFeedback, entries.length ? "" : emptyMessage);
  } catch (error) {
    if (token !== browseRequest || !picker.open) return;
    feedback(pickerFeedback, error.message, true);
  }

  pickerUp.disabled = !path;
  updatePickerSelection();
  if (moveFocus) {
    const firstEntry = pickerList.querySelector("button");
    (firstEntry || (pickerUp.disabled ? byId("picker-close") : pickerUp)).focus();
  }
}

function openPicker(mode) {
  pickerMode = mode;
  pickerTitle.textContent = mode === "file" ? "Choose a requirements file" : "Choose a delivery folder";
  pickerSelect.textContent = mode === "file" ? "Select file" : "Select this folder";
  picker.showModal();
  const initialPath = mode === "file" ? folderOf(requirementsPath ?? "") : (deliveryPath ?? "");
  browse(initialPath, false, mode === "file" ? requirementsPath : null);
}

sampleButton.addEventListener("click", () => {
  requirementsPath = "fixtures/exr/contract.json";
  deliveryPath = "fixtures/exr/delivery";
  updateSetup();
  feedback(setupFeedback, "Sample ready to validate.");
});
requirementsButton.addEventListener("click", () => openPicker("file"));
deliveryButton.addEventListener("click", () => openPicker("folder"));
byId("picker-close").addEventListener("click", () => picker.close());
picker.addEventListener("close", () => { browseRequest += 1; });
pickerUp.addEventListener("click", () => browse(folderOf(currentFolder ?? pickerPath.textContent), true));
pickerSelect.addEventListener("click", () => {
  if (pickerMode === "file") {
    requirementsPath = selectedFile;
  } else {
    deliveryPath = currentFolder;
  }
  picker.close();
  feedback(setupFeedback);
  updateSetup();
});

function statusPill(status) {
  const known = Object.hasOwn(statusNames, status);
  return element("span", known ? `status status-${status}` : "status", known ? statusNames[status] : "Unknown");
}

function timestamp(value, className) {
  const date = new Date(value);
  const time = element("time", className, dateFormat.format(date));
  time.dateTime = date.toISOString();
  return time;
}

function highlightSavedRun() {
  for (const button of historyList.querySelectorAll("button")) {
    button.setAttribute("aria-current", String(button.dataset.runId === displayedRun));
  }
}

async function refreshSavedRuns() {
  const token = ++historyRequest;
  try {
    const { runs } = await request("/api/runs");
    if (token !== historyRequest) return;
    const items = runs.map((run) => {
      const button = element("button", "history-button");
      button.type = "button";
      button.dataset.runId = run.id;
      const label = element("span");
      label.append(element("span", "history-name", run.contract_id), timestamp(run.created_at, "history-time"));
      button.append(label, statusPill(run.status));
      button.addEventListener("click", () => openSavedRun(run.id));
      const item = element("li");
      item.append(button);
      return item;
    });
    historyList.replaceChildren(...items);
    feedback(historyState, runs.length ? "" : "No saved runs yet.");
    highlightSavedRun();
  } catch (error) {
    if (token === historyRequest) feedback(historyState, error.message, true);
  }
}

async function openSavedRun(id) {
  const token = ++reportRequest;
  feedback(historyState, "Opening saved run…");
  try {
    const record = await request(`/api/runs/${encodeURIComponent(id)}`);
    if (token !== reportRequest) return;
    feedback(historyState);
    showReport(record);
  } catch (error) {
    if (token !== reportRequest) return;
    feedback(historyState, error.message, true);
  }
}

setupForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (running || requirementsPath === null || deliveryPath === null) return;
  running = true;
  const token = ++reportRequest;
  updateSetup();
  feedback(setupFeedback, "Checking the delivery…");
  try {
    const record = await request("/api/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ contract_path: requirementsPath, delivery_path: deliveryPath }),
    });
    feedback(setupFeedback, "Validation saved.");
    if (token === reportRequest) showReport(record);
    await refreshSavedRuns();
  } catch (error) {
    feedback(setupFeedback, error.message, true);
  } finally {
    running = false;
    updateSetup();
  }
});

function reportOverview(record) {
  const overview = element("div", "report-overview");
  const title = element("div", "report-overview-top");
  title.append(element("p", "contract-name", record.report.contract_id), statusPill(record.report.status));
  const date = timestamp(record.created_at, "report-date");
  const paths = element("dl", "report-paths");
  for (const [label, path] of [
    ["Requirements", record.contract_path],
    ["Delivery", record.delivery_path],
  ]) {
    const row = element("div");
    row.append(element("dt", "", label), element("dd", "", displayPath(path)));
    paths.append(row);
  }
  overview.append(title, date, paths);
  return overview;
}

function evidenceTable(rows, label, valueClass = "") {
  const table = element("table", "evidence-table");
  table.setAttribute("aria-label", label);
  const headings = table.createTHead().insertRow();
  for (const title of ["Check", "Expected", "Observed"]) {
    const heading = element("th", "", title);
    heading.scope = "col";
    headings.append(heading);
  }
  const body = table.createTBody();
  for (const [check, expected, observed, differs] of rows) {
    const row = body.insertRow();
    const heading = element("th", "", check);
    heading.scope = "row";
    const expectedCell = element("td", `evidence-value ${valueClass}`, expected ?? "Unavailable");
    const observedCell = element("td", `evidence-value ${valueClass}`, observed ?? "Unavailable");
    if (differs) observedCell.classList.add("difference");
    row.append(heading, expectedCell, observedCell);
  }
  return table;
}

function frameRows(frame) {
  const expected = frame.expected;
  const observed = frame.observed;
  const metadata = [
    ["Dimensions", (header) => `${header.width} × ${header.height} px`],
    ["Channels", (header) => header.channels.join(", ")],
    ["Color ID", (header) => header.color_interop_id ?? "Missing"],
  ];
  return metadata.map(([label, value]) => {
    const expectedValue = value(expected);
    const observedValue = observed ? value(observed) : null;
    return [label, expectedValue, observedValue, observed !== null && expectedValue !== observedValue];
  });
}

function evidenceItem(check, open) {
  const frame = Object.hasOwn(check, "frame");
  const item = element("details", "evidence-item");
  const summary = element("summary");
  summary.append(element("span", "evidence-path", check.path), statusPill(check.status));
  item.append(summary);
  item.open = open;

  const addEvidence = () => {
    const body = element("div", "evidence-body");
    const explanation = Object.hasOwn(evidenceNotes, check.code) ? evidenceNotes[check.code] : check.code;
    body.append(element("p", "evidence-note", explanation));
    if (frame) {
      body.append(evidenceTable(frameRows(check), `Frame ${check.frame} header evidence`));
    } else {
      const { expected_sha256, observed_sha256 } = check;
      const differs = observed_sha256 !== null && expected_sha256 !== observed_sha256;
      body.append(evidenceTable([["SHA-256", expected_sha256, observed_sha256, differs]], "File checksum evidence", "checksum"));
    }
    item.append(body);
  };

  if (open) {
    addEvidence();
  } else {
    const onOpen = () => {
      if (!item.open) return;
      addEvidence();
      item.removeEventListener("toggle", onOpen);
    };
    item.addEventListener("toggle", onOpen);
  }
  return item;
}

function evidenceList(checks) {
  const list = element("div", "evidence-list");
  const open = checks.find((check) => check.status === "fail")
    ?? checks.find((check) => check.status === "review")
    ?? checks[0];
  const rows = document.createDocumentFragment();
  for (const check of checks) {
    rows.append(evidenceItem(check, check === open));
  }
  list.append(rows);
  return list;
}

function reportSection(title, count) {
  const section = element("section", "report-section");
  const heading = element("h3", "", title);
  heading.append(element("span", "", `(${count})`));
  section.append(heading);
  return section;
}

function sequenceItem(sequence) {
  const item = element("details", "evidence-item");
  item.open = true;
  const summary = element("summary");
  const pattern = element("span", "evidence-path", sequence.pattern);
  const count = sequence.frames.length;
  pattern.append(element("span", "count", `${count} ${count === 1 ? "frame" : "frames"}`));
  summary.append(pattern, statusPill(sequence.status));
  const body = element("div", "evidence-body");
  if (sequence.dependencies.length) {
    const dependencies = element("div", "dependencies evidence-note");
    dependencies.append(element("p", "", "Dependencies checked under Files"));
    const files = element("ul");
    files.append(...sequence.dependencies.map((path) => element("li", "", path)));
    dependencies.append(files);
    body.append(dependencies);
  }
  body.append(evidenceList(sequence.frames));
  item.append(summary, body);
  return item;
}

function showReport(record) {
  const { artifacts, sequences = [] } = record.report;
  const sections = document.createDocumentFragment();
  sections.append(reportOverview(record));
  if (sequences.length) {
    const section = reportSection("EXR sequences", sequences.length);
    const list = element("div", "evidence-list");
    list.append(...sequences.map(sequenceItem));
    section.append(list);
    sections.append(section);
  }
  if (artifacts.length) {
    const section = reportSection("Files", artifacts.length);
    section.append(evidenceList(artifacts));
    sections.append(section);
  }
  reportContent.replaceChildren(sections);
  displayedRun = record.id;
  downloadReport.href = `/api/runs/${encodeURIComponent(record.id)}/download`;
  downloadReport.hidden = false;
  highlightSavedRun();
  reportTitle.focus();
  feedback(reportFeedback, `${record.report.contract_id} · ${statusNames[record.report.status]}`);
}

refreshSavedRuns();
