"use strict";

import { openBatchDialog } from "./batch.js";
import { openRunComparison } from "./compare_runs.js";
import { openEvidenceVerifier } from "./verify_evidence.js";

const byId = (id) => document.getElementById(id);
byId("verify-evidence").addEventListener("click", openEvidenceVerifier);
const setupForm = byId("setup-form");
const setupModes = byId("setup-modes");
const deliveryFields = byId("delivery-fields");
const sampleButton = byId("load-sample");
const rehearsalButton = byId("load-rehearsal");
const requirementsButton = byId("choose-requirements");
const deliveryButton = byId("choose-delivery");
const runButton = byId("run");
const batchButton = byId("batch-run");
const setupFeedback = byId("setup-feedback");
const showProfile = byId("show-profile");
const importShotListButton = byId("import-shot-list");
const shotListFile = byId("shot-list-file");
const shotListSelect = byId("shot-list");
const shotListShot = byId("shot-list-shot");
const shotListFeedback = byId("shot-list-feedback");
const shotListMappingDialog = byId("shot-list-mapping-dialog");
const shotListMappingForm = byId("shot-list-mapping-form");
const shotListMappingFields = byId("shot-list-mapping-fields");
const shotListMappingSelects = [...shotListMappingFields.querySelectorAll("select[name]")];
const shotListMappingReuse = byId("shot-list-mapping-reuse");
const shotListMappingCancel = byId("shot-list-mapping-cancel");
const shotListMappingImport = byId("shot-list-mapping-import");
const shotListMappingFeedback = byId("shot-list-mapping-feedback");
const profileDialog = byId("profile-dialog");
const profileForm = byId("profile-form");
const profileFeedback = byId("profile-feedback");
const saveProfile = byId("save-profile");
const shotInput = byId("shot");
const firstFrame = byId("first-frame");
const lastFrame = byId("last-frame");
const previewButton = byId("preview-requirements");
const previewPanel = byId("requirements-preview");
const previewFeedback = byId("preview-feedback");
const historyList = byId("history-list");
const historyState = byId("history-state");
const historySearch = byId("history-search");
const historyStatus = byId("history-status");
const reportTitle = byId("report-title");
const reportContent = byId("report-content");
const reportFeedback = byId("report-feedback");
const downloadReport = byId("download-report");
const downloadHtmlReport = byId("download-html-report");
const downloadEvidence = byId("download-evidence");
const loadRunInputs = byId("load-run-inputs");
const compareRunsButton = byId("compare-runs");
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
const packageNotes = {
  valid_bag: "The package structure and checksums passed.",
  invalid_bag: "BagIt found an error in the package.",
  unsafe_bag_path: "The package contains a path outside the supported local file rules.",
  unsupported_bag_profile: "This check supports BagIt 1.0 packages with one SHA-256 payload manifest.",
  bagit_reader_unavailable: "The BagIt validator is unavailable.",
  bag_unreadable: "The validator could not read the package.",
};
const dateFormat = new Intl.DateTimeFormat(undefined, {
  dateStyle: "medium",
  timeStyle: "short",
});

let requirementsPath = null;
let deliveryPath = null;
let bagPath = null;
let setupMode = "delivery";
let previewRequest = 0;
let previewing = false;
let previewed = false;
let loadingProfiles = true;
let savingProfile = false;
const profiles = new Map();
let shotLists = [];
let selectedShotList = null;
let shotListRequest = 0;
let loadingShotLists = true;
let importingShotList = false;
let pendingShotListFile = null;
let manualShot = null;
let running = false;
let loadingRunInputs = false;
let loadingRehearsal = false;
let displayedRun = null;
let reportRequest = 0;
let historyRequest = 0;
let savedRuns = [];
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

function post(url, payload) {
  return request(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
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
  const generated = setupMode === "delivery";
  const bag = setupMode === "bag";
  const folder = bag ? bagPath : deliveryPath;
  const busy = running || loadingRunInputs || importingShotList || loadingRehearsal;
  deliveryFields.hidden = !generated;
  deliveryFields.disabled = !generated || busy;
  setupModes.disabled = busy;
  byId("requirements-fields").hidden = generated;
  byId("preview-controls").hidden = !generated;
  showPath("requirements-path", requirementsPath, "Choose a JSON file");
  showPath("delivery-path", folder, "Choose a folder");
  byId("delivery-folder-label").textContent = bag ? "BagIt folder" : "Delivery folder";
  byId("bag-folder-help").hidden = !bag;
  deliveryButton.setAttribute("aria-label", bag ? "Browse for a BagIt folder" : "Browse for a delivery folder");
  deliveryButton.setAttribute("aria-describedby", bag ? "delivery-path bag-folder-help" : "delivery-path");
  const ready = generated ? previewed && deliveryDetailsReady() : requirementsPath !== null;
  runButton.disabled = busy || !ready || folder === null;
  runButton.textContent = running ? "Validating…" : "Run validation";
  batchButton.hidden = !generated || !selectedShotList;
  batchButton.disabled = busy || !showProfile.value || deliveryPath === null;
  previewButton.disabled = busy || previewing || !deliveryDetailsReady();
  previewButton.textContent = previewing ? "Loading checks…" : "Preview checks";
  sampleButton.disabled = busy || (generated && loadingProfiles);
  rehearsalButton.disabled = busy || loadingProfiles || loadingShotLists;
  requirementsButton.disabled = busy;
  deliveryButton.disabled = busy;
  loadRunInputs.disabled = busy || loadingProfiles || loadingShotLists;
  importShotListButton.disabled = busy || loadingShotLists;
  shotListSelect.disabled = importingShotList;
  shotListShot.disabled = !selectedShotList || importingShotList;
}

function deliveryDetailsReady() {
  if (shotListSelect.value) return Boolean(showProfile.value && selectedShotList && shotListShot.value);
  return Boolean(showProfile.value && shotInput.value.trim() && firstFrame.value && lastFrame.value
    && firstFrame.validity.valid && lastFrame.validity.valid);
}

function deliveryDetails() {
  if (shotListSelect.value) {
    return {
      profile_id: showProfile.value,
      shot_list_id: selectedShotList.id,
      shot: shotListShot.value,
    };
  }
  return {
    profile_id: showProfile.value,
    shot: shotInput.value.trim(),
    first_frame: firstFrame.valueAsNumber,
    last_frame: lastFrame.valueAsNumber,
  };
}

function option(label, value = "") {
  const item = element("option", "", label);
  item.value = value;
  return item;
}

function numberedShotLists() {
  const versions = new Map();
  const oldestFirst = [...shotLists].sort((left, right) => (
    left.imported_at.localeCompare(right.imported_at) || left.id.localeCompare(right.id)
  ));
  return oldestFirst.map((list) => {
    const number = (versions.get(list.filename) ?? 0) + 1;
    versions.set(list.filename, number);
    return { list, number };
  }).reverse();
}

function shotListLabel(list, number) {
  const date = dateFormat.format(new Date(list.imported_at));
  return `${list.filename} · Import ${number} · ${date}`;
}

function renderShotLists(selected = shotListSelect.value) {
  const options = document.createDocumentFragment();
  for (const { list, number } of numberedShotLists()) {
    options.append(option(shotListLabel(list, number), list.id));
  }
  shotListSelect.replaceChildren(option("Choose an imported shot list"), options);
  shotListSelect.value = selected;
  byId("shot-list-picker").hidden = shotLists.length === 0;
}

async function loadShotLists() {
  try {
    const { lists } = await request("/api/shot-lists");
    shotLists = lists;
    renderShotLists();
  } catch (error) {
    feedback(shotListFeedback, error.message, true);
  } finally {
    loadingShotLists = false;
    updateSetup();
  }
}

function showShotFields() {
  const fromList = Boolean(shotListSelect.value);
  if (fromList && !manualShot) {
    manualShot = { shot: shotInput.value, first_frame: firstFrame.value, last_frame: lastFrame.value };
  }
  if (fromList || manualShot) {
    const selected = selectedShotList?.shots.find(({ shot }) => shot === shotListShot.value);
    const values = fromList ? selected : manualShot;
    shotInput.value = values?.shot ?? "";
    firstFrame.value = values?.first_frame ?? "";
    lastFrame.value = values?.last_frame ?? "";
  }
  for (const field of [shotInput, firstFrame, lastFrame]) {
    field.readOnly = fromList;
    field.required = !fromList;
  }
  if (!fromList) manualShot = null;
}

function showShotList(list, placeholder = "Choose a shot") {
  selectedShotList = list;
  const options = document.createDocumentFragment();
  for (const row of list?.shots ?? []) {
    options.append(option(`${row.shot} · ${row.first_frame}–${row.last_frame}`, row.shot));
  }
  shotListShot.replaceChildren(option(placeholder), options);
  byId("shot-list-shot-picker").hidden = !shotListSelect.value;
  showShotFields();
  clearPreview();
  feedback(setupFeedback);
  updateSetup();
}

async function chooseShotList() {
  const id = shotListSelect.value;
  const token = ++shotListRequest;
  showShotList(null, id ? "Loading shots…" : "Choose a shot");
  feedback(shotListFeedback);
  if (!id) return;
  try {
    const list = await request(`/api/shot-lists/${encodeURIComponent(id)}`);
    if (token === shotListRequest) showShotList(list);
  } catch (error) {
    if (token !== shotListRequest) return;
    showShotList(null, "Shots unavailable");
    feedback(shotListFeedback, error.message, true);
  }
}

function uploadShotList(path, file, columns) {
  const params = new URLSearchParams(columns);
  params.set("filename", file.name);
  return request(`${path}?${params}`, {
    method: "POST",
    headers: { "Content-Type": "text/csv" },
    body: file,
  });
}

function updateShotListMapping() {
  const chosen = shotListMappingSelects.map((select) => select.value).filter(Boolean);
  const duplicates = new Set(chosen).size !== chosen.length;
  shotListMappingFields.disabled = importingShotList;
  shotListMappingCancel.disabled = importingShotList;
  shotListMappingImport.disabled = importingShotList || duplicates || chosen.length < shotListMappingSelects.length;
  return duplicates;
}

function applyShotListMapping(columns) {
  for (const select of shotListMappingSelects) {
    select.value = columns[select.name.replace(/_column$/, "")];
  }
}

function renderPreviousShotListMappings(filename, headings) {
  const available = new Set(headings);
  const compatible = numberedShotLists().filter(({ list }) => {
    if (!list.columns) return false;
    const { shot, first_frame, last_frame } = list.columns;
    const required = new Set([shot, first_frame, last_frame]);
    return required.size === 3 && [...required].every((heading) => available.has(heading));
  });
  const suggested = compatible.find(({ list }) => list.filename === filename);
  const choices = suggested ? [suggested, ...compatible.filter((entry) => entry !== suggested)] : compatible;
  shotListMappingReuse.replaceChildren(option("Choose a previous import"));
  for (const entry of choices) {
    const label = shotListLabel(entry.list, entry.number);
    shotListMappingReuse.append(option(entry === suggested ? `Suggested · ${label}` : label, entry.list.id));
  }
  byId("shot-list-mapping-reuse-field").hidden = choices.length === 0;
  byId("shot-list-mapping-reuse-help").textContent = suggested
    ? "The suggested mapping comes from the latest compatible import with this filename."
    : "Choose a previous import to fill the columns below.";
}

function openShotListMapping(file, { headings, sample_rows, default_mapping }) {
  pendingShotListFile = file;
  byId("shot-list-mapping-file").textContent = file.name;
  for (const select of shotListMappingSelects) {
    select.replaceChildren(option("Choose a column"), ...headings.map((heading) => option(heading, heading)));
  }
  if (default_mapping) applyShotListMapping(default_mapping);
  renderPreviousShotListMappings(file.name, headings);

  const table = byId("shot-list-sample");
  const header = element("tr");
  for (const heading of headings) {
    const cell = element("th", "", heading);
    cell.scope = "col";
    header.append(cell);
  }
  table.tHead.replaceChildren(header);
  table.tBodies[0].replaceChildren(...sample_rows.map((values) => {
    const row = element("tr");
    row.append(...values.map((value) => element("td", "", value)));
    return row;
  }));
  feedback(shotListMappingFeedback);
  updateShotListMapping();
  importShotListButton.focus();
  shotListMappingDialog.showModal();
}

async function inspectShotList(file) {
  importingShotList = true;
  updateSetup();
  feedback(shotListFeedback, `Reading ${file.name}…`);
  let preview;
  try {
    preview = await uploadShotList("/api/shot-lists/preview", file);
  } catch (error) {
    feedback(shotListFeedback, error.message, true);
  } finally {
    importingShotList = false;
    updateSetup();
  }
  if (!preview) return;
  if (preview.default_mapping && preview.headings.length === 3) {
    importShotList(file);
  } else {
    feedback(shotListFeedback);
    openShotListMapping(file, preview);
  }
}

async function importShotList(file, columns) {
  const token = shotListRequest;
  const mapped = Boolean(columns);
  const status = mapped ? shotListMappingFeedback : shotListFeedback;
  importingShotList = true;
  updateSetup();
  if (mapped) updateShotListMapping();
  feedback(status, `Importing ${file.name}…`);
  let list;
  try {
    list = await uploadShotList("/api/shot-lists", file, columns);
  } catch (error) {
    feedback(status, error.message, true);
  } finally {
    importingShotList = false;
    updateSetup();
    if (mapped) updateShotListMapping();
  }
  if (!list) return;
  if (mapped) shotListMappingDialog.close();

  if (!shotLists.some(({ id }) => id === list.id)) shotLists.unshift(list);
  const useImported = token === shotListRequest && setupMode === "delivery" && !running;
  renderShotLists(useImported ? list.id : shotListSelect.value);
  if (useImported) {
    shotListRequest += 1;
    showShotList(list);
    shotListShot.focus();
  }
  const count = list.shots.length;
  feedback(shotListFeedback, `Imported ${count} ${count === 1 ? "shot" : "shots"} from ${list.filename}.`);
}

function renderProfiles(selected = showProfile.value) {
  const options = [...profiles.values()].map((profile) => option(profile.name, profile.id));
  showProfile.replaceChildren(option("Choose a show profile"), ...options);
  showProfile.value = profiles.has(selected) ? selected : "";
}

async function loadProfiles() {
  const status = byId("profiles-feedback");
  try {
    const listing = await request("/api/profiles");
    for (const profile of listing.profiles) profiles.set(profile.id, profile);
    feedback(status);
  } catch (error) {
    feedback(status, error.message, true);
  } finally {
    loadingProfiles = false;
    renderProfiles();
    updateSetup();
  }
}

function clearPreview() {
  previewRequest += 1;
  previewing = false;
  previewed = false;
  previewPanel.hidden = true;
  byId("preview-content").replaceChildren();
  feedback(previewFeedback);
}

function expectedChecks(contract, shotSource) {
  const sequence = contract.sequences[0];
  const count = sequence.last_frame - sequence.first_frame + 1;
  const description = element("dl", "check-list");
  if (shotSource?.type === "csv") {
    description.append(
      element("dt", "", "Shot list"), element("dd", "", shotSource.filename),
      element("dt", "", "Shot"), element("dd", "", shotSource.shot),
    );
  }
  for (const [label, value] of [
    ["EXR files", sequence.pattern],
    ["Frames", `${sequence.first_frame}–${sequence.last_frame} (${count} ${count === 1 ? "frame" : "frames"})`],
    ["Frame padding", `${sequence.padding} digits`],
    ["Dimensions", `${sequence.width} × ${sequence.height} px`],
    ["Channels", sequence.channels.join(", ")],
    ["Color ID", sequence.color_interop_id],
  ]) {
    description.append(element("dt", "", label), element("dd", "", value));
  }
  return description;
}

function framePresence(presence) {
  const { expected, found, examples } = presence;
  const section = element("div", "frame-presence");
  section.append(element("p", "frame-presence-summary", `${found} of ${expected} expected frame files found`));
  if (found === expected) return section;

  section.classList.add("frame-presence-incomplete");
  section.append(element("p", "", "Check the delivery folder and these expected paths."));
  const paths = element("ul", "frame-presence-paths");
  for (const example of examples) {
    const label = example.code === "missing" ? "Missing" : "Unavailable";
    paths.append(element("li", "", `${label} · ${example.path}`));
  }
  section.append(paths);
  return section;
}

async function previewRequirements() {
  if (running || !deliveryDetailsReady()) return;
  clearPreview();
  const token = previewRequest;
  previewing = true;
  updateSetup();
  feedback(previewFeedback, "Preparing the expected checks…");
  try {
    const inputs = deliveryDetails();
    if (deliveryPath !== null) inputs.delivery_path = deliveryPath;
    const { contract, shot_source, frame_presence } = await post("/api/requirements/preview", inputs);
    if (token !== previewRequest) return;
    const content = byId("preview-content");
    if (frame_presence) content.append(framePresence(frame_presence));
    content.append(expectedChecks(contract, shot_source));
    previewPanel.hidden = false;
    previewed = true;
    feedback(previewFeedback, deliveryPath === null ? "Choose a delivery folder to run validation." : "");
  } catch (error) {
    if (token === previewRequest) feedback(previewFeedback, error.message, true);
  } finally {
    if (token === previewRequest) {
      previewing = false;
      updateSetup();
    }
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
  const file = mode === "file";
  const folder = setupMode === "bag" ? bagPath : deliveryPath;
  const folderLabel = setupMode === "bag" ? "BagIt folder" : "delivery folder";
  pickerTitle.textContent = file ? "Choose a requirements file" : `Choose a ${folderLabel}`;
  pickerSelect.textContent = file ? "Select file" : "Select this folder";
  picker.showModal();
  const initialPath = file ? folderOf(requirementsPath ?? "") : (folder ?? "");
  browse(initialPath, false, file ? requirementsPath : null);
}

sampleButton.addEventListener("click", () => {
  if (setupMode === "bag") {
    bagPath = "fixtures/bagit/missing-frame";
  } else {
    deliveryPath = "fixtures/exr/delivery";
  }
  if (setupMode !== "delivery") {
    requirementsPath = "fixtures/exr/contract.json";
    feedback(setupFeedback, setupMode === "bag"
      ? "The sample package omits frame 1002."
      : "Sample ready to validate.");
  } else {
    if (!profiles.has("sample-exr")) {
      feedback(setupFeedback, "Could not load the sample show profile.", true);
      updateSetup();
      return;
    }
    shotListSelect.value = "";
    chooseShotList();
    showProfile.value = "sample-exr";
    shotInput.value = "shot";
    firstFrame.value = "1001";
    lastFrame.value = "1003";
    feedback(setupFeedback);
    previewRequirements();
  }
  updateSetup();
});

rehearsalButton.addEventListener("click", async () => {
  if (rehearsalButton.disabled) return;
  loadingRehearsal = true;
  updateSetup();
  feedback(setupFeedback, "Loading the studio rehearsal…");
  try {
    const { profile, shot_list, delivery_path } = await post("/api/rehearsal", {});
    setupMode = "delivery";
    setupModes.querySelector('input[value="delivery"]').checked = true;
    deliveryPath = delivery_path;
    profiles.set(profile.id, profile);
    renderProfiles(profile.id);
    if (!shotLists.some(({ id }) => id === shot_list.id)) shotLists.unshift(shot_list);
    shotListRequest += 1;
    renderShotLists(shot_list.id);
    showShotList(shot_list);
    feedback(setupFeedback, "Northline is ready. Choose a shot or validate all three together.");
  } catch (error) {
    feedback(setupFeedback, error.message, true);
  } finally {
    loadingRehearsal = false;
    updateSetup();
  }
});

setupModes.addEventListener("change", (event) => {
  setupMode = event.target.value;
  clearPreview();
  feedback(setupFeedback);
  updateSetup();
});
deliveryFields.addEventListener("input", (event) => {
  if (![showProfile, shotInput, firstFrame, lastFrame].includes(event.target)) return;
  clearPreview();
  feedback(setupFeedback);
  updateSetup();
});
importShotListButton.addEventListener("click", () => shotListFile.click());
shotListFile.addEventListener("change", () => {
  const [file] = shotListFile.files;
  shotListFile.value = "";
  if (file && setupMode === "delivery" && !importShotListButton.disabled) inspectShotList(file);
});
shotListMappingForm.addEventListener("change", (event) => {
  if (event.target === shotListMappingReuse) {
    const list = shotLists.find(({ id }) => id === shotListMappingReuse.value);
    if (list) applyShotListMapping(list.columns);
  } else {
    shotListMappingReuse.value = "";
  }
  const duplicates = updateShotListMapping();
  feedback(shotListMappingFeedback, duplicates ? "Choose a different column for each field." : "", duplicates);
});
shotListMappingForm.addEventListener("submit", (event) => {
  event.preventDefault();
  if (!pendingShotListFile || shotListMappingImport.disabled) return;
  importShotList(pendingShotListFile, new FormData(shotListMappingForm));
});
shotListMappingCancel.addEventListener("click", () => shotListMappingDialog.close());
shotListMappingDialog.addEventListener("cancel", (event) => {
  if (importingShotList) event.preventDefault();
});
shotListMappingDialog.addEventListener("close", () => { pendingShotListFile = null; });
shotListSelect.addEventListener("change", chooseShotList);
shotListShot.addEventListener("change", () => {
  showShotFields();
  clearPreview();
  feedback(setupFeedback);
  updateSetup();
});
byId("manual-shot").addEventListener("click", () => {
  shotListSelect.value = "";
  chooseShotList();
  shotInput.focus();
});
previewButton.addEventListener("click", previewRequirements);

byId("new-profile").addEventListener("click", () => {
  profileForm.reset();
  feedback(profileFeedback);
  profileDialog.showModal();
});
const profileClose = byId("profile-close");
profileClose.addEventListener("click", () => profileDialog.close());
profileDialog.addEventListener("cancel", (event) => {
  if (savingProfile) event.preventDefault();
});
profileForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (savingProfile) return;
  const fields = new FormData(profileForm);
  const payload = {
    name: fields.get("name").trim(),
    width: Number(fields.get("width")),
    height: Number(fields.get("height")),
    channels: fields.get("channels").split(",").map((channel) => channel.trim()),
    color_interop_id: fields.get("color_interop_id").trim(),
    pattern: fields.get("pattern").trim(),
    padding: Number(fields.get("padding")),
  };
  savingProfile = true;
  saveProfile.disabled = true;
  profileClose.disabled = true;
  feedback(profileFeedback, "Saving profile…");
  try {
    const profile = await post("/api/profiles", payload);
    profiles.set(profile.id, profile);
    renderProfiles(profile.id);
    clearPreview();
    updateSetup();
    profileDialog.close();
    showProfile.focus();
    feedback(setupFeedback, "Show profile saved and selected.");
  } catch (error) {
    feedback(profileFeedback, error.message, true);
  } finally {
    saveProfile.disabled = false;
    profileClose.disabled = false;
    savingProfile = false;
  }
});

requirementsButton.addEventListener("click", () => openPicker("file"));
deliveryButton.addEventListener("click", () => openPicker("folder"));
byId("picker-close").addEventListener("click", () => picker.close());
picker.addEventListener("close", () => { browseRequest += 1; });
pickerUp.addEventListener("click", () => browse(folderOf(currentFolder ?? pickerPath.textContent), true));
pickerSelect.addEventListener("click", () => {
  let refreshPreview = false;
  if (pickerMode === "file") {
    requirementsPath = selectedFile;
  } else if (setupMode === "bag") {
    bagPath = currentFolder;
  } else {
    refreshPreview = setupMode === "delivery" && currentFolder !== deliveryPath && (previewed || previewing);
    deliveryPath = currentFolder;
  }
  picker.close();
  feedback(setupFeedback);
  updateSetup();
  if (refreshPreview) previewRequirements();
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
    button.setAttribute("aria-current", String(button.dataset.runId === displayedRun?.id));
  }
}

function comparisonCandidates() {
  if (
    !displayedRun
    || isHandoffReport(displayedRun.report)
    || (!displayedRun.contract && typeof displayedRun.requirements_text !== "string")
  ) return [];
  return savedRuns.filter(run => (
    !run.package_kind
    && run.created_at < displayedRun.created_at
    && run.contract_id === displayedRun.report.contract_id
  ));
}

compareRunsButton.addEventListener("click", () => {
  const candidates = comparisonCandidates();
  if (candidates.length) openRunComparison({ current: displayedRun, candidates, showRun: openSavedRun });
});

function renderSavedRuns() {
  const query = historySearch.value.trim().toLowerCase();
  const status = historyStatus.value;
  const visible = savedRuns.filter((run) => {
    if (status && run.status !== status) return false;
    return [run.shot, run.profile_name, run.contract_id, run.delivery_path, run.contract_path, run.package_kind]
      .some(value => value?.toLowerCase().includes(query));
  });
  const items = visible.map((run) => {
    const button = element("button", "history-button");
    button.type = "button";
    button.dataset.runId = run.id;
    const label = element("span");
    const name = run.profile_name ? `${run.shot} · ${run.profile_name}` : run.contract_id;
    const labelText = run.package_kind === "bagit" ? `${name} · BagIt` : name;
    label.append(element("span", "history-name", labelText), timestamp(run.created_at, "history-time"));
    button.append(label, statusPill(run.status));
    button.addEventListener("click", () => openSavedRun(run.id));
    const item = element("li");
    item.append(button);
    return item;
  });
  historyList.replaceChildren(...items);
  byId("history-filters").hidden = !savedRuns.length;
  feedback(historyState, visible.length ? "" : (savedRuns.length ? "No runs match these filters." : "No saved runs yet."));
  highlightSavedRun();
  compareRunsButton.hidden = comparisonCandidates().length === 0;
}

historySearch.addEventListener("input", renderSavedRuns);
historyStatus.addEventListener("change", renderSavedRuns);

async function refreshSavedRuns() {
  const token = ++historyRequest;
  try {
    const { runs } = await request("/api/runs");
    if (token !== historyRequest) return;
    savedRuns = runs;
    renderSavedRuns();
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

batchButton.addEventListener("click", () => {
  if (batchButton.disabled || batchButton.hidden) return;
  const profile = profiles.get(showProfile.value);
  const list = selectedShotList;
  const folder = deliveryPath;
  openBatchDialog({
    profileName: profile.name,
    fileName: list.filename,
    deliveryLabel: displayPath(folder),
    shots: list.shots,
    submit: shot => post("/api/runs", {
      profile_id: profile.id,
      shot_list_id: list.id,
      shot,
      delivery_path: folder,
    }),
    showRun: openSavedRun,
    onComplete: refreshSavedRuns,
  });
});

loadRunInputs.addEventListener("click", async () => {
  if (!displayedRun || loadRunInputs.disabled) return;
  const record = displayedRun;
  loadingRunInputs = true;
  updateSetup();
  try {
    const bag = isHandoffReport(record.report);
    const source = record.shot_source;
    const list = source ? await request(`/api/shot-lists/${encodeURIComponent(source.shot_list_id)}`) : null;
    if (displayedRun !== record) return;
    if (record.contract && !profiles.has(record.profile_id)) {
      throw new Error("The saved show profile is unavailable.");
    }
    if (source && !list.shots.some(({ shot }) => shot === source.shot)) {
      throw new Error("The saved shot is unavailable in the imported list.");
    }

    shotListRequest += 1;
    shotListSelect.value = "";
    showShotList(null);
    feedback(shotListFeedback);
    if (bag) {
      bagPath = record.delivery_path;
    } else {
      deliveryPath = record.delivery_path;
    }
    requirementsPath = record.contract_path;
    setupMode = bag ? "bag" : (record.contract ? "delivery" : "file");
    setupModes.querySelector(`input[value="${setupMode}"]`).checked = true;
    if (record.contract) {
      const sequence = record.contract.sequences[0];
      showProfile.value = record.profile_id;
      shotInput.value = record.shot;
      firstFrame.value = sequence.first_frame;
      lastFrame.value = sequence.last_frame;
    }
    if (list) {
      if (!shotLists.some(({ id }) => id === list.id)) shotLists.push(list);
      renderShotLists(list.id);
      showShotList(list);
      shotListShot.value = source.shot;
      showShotFields();
    }
    clearPreview();
    const folder = bag ? "BagIt folder" : "delivery folder";
    feedback(setupFeedback, `Inputs loaded. Review the ${folder} before running.`);
  } catch (error) {
    feedback(setupFeedback, error.message, true);
  } finally {
    loadingRunInputs = false;
    updateSetup();
    if (displayedRun === record) deliveryButton.focus();
  }
});

setupForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (runButton.disabled) return;
  const bag = setupMode === "bag";
  const requirements = setupMode === "delivery" ? deliveryDetails() : { contract_path: requirementsPath };
  const location = bag ? { bag_path: bagPath } : { delivery_path: deliveryPath };
  running = true;
  const token = ++reportRequest;
  updateSetup();
  feedback(setupFeedback, bag ? "Checking the BagIt package…" : "Checking the delivery…");
  try {
    const record = await post("/api/runs", { ...requirements, ...location });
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

function isHandoffReport(report) {
  return Object.hasOwn(report, "handoff_report_version");
}

function reportOverview(record) {
  const overview = element("div", "report-overview");
  const title = element("div", "report-overview-top");
  const name = record.contract ? `${record.shot} · ${record.profile_name}` : record.report.contract_id;
  title.append(element("p", "contract-name", name), statusPill(record.report.status));
  const date = timestamp(record.created_at, "report-date");
  const paths = element("dl", "report-paths");
  const folderLabel = isHandoffReport(record.report) ? "BagIt folder" : "Delivery";
  const locations = [[folderLabel, displayPath(record.delivery_path)]];
  if (!record.contract) locations.unshift(["Requirements", displayPath(record.contract_path)]);
  if (record.shot_source?.type === "csv") {
    const source = record.shot_source;
    locations.push(["Shot list", source.filename], ["Shot frames", `${source.first_frame}–${source.last_frame}`]);
  }
  for (const [label, location] of locations) {
    const row = element("div");
    row.append(element("dt", "", label), element("dd", "", location));
    paths.append(row);
  }
  overview.append(title, date, paths);
  if (record.shot_source?.type === "csv") {
    const details = element("details", "saved-requirements");
    const identifiers = element("dl", "check-list");
    identifiers.append(
      element("dt", "", "Import ID"),
      element("dd", "", record.shot_source.shot_list_id),
      element("dt", "", "CSV fingerprint"),
      element("dd", "", record.shot_source.sha256),
    );
    const columns = record.shot_source.columns;
    if (columns) {
      identifiers.append(
        element("dt", "", "Shot name column"), element("dd", "", columns.shot),
        element("dt", "", "First frame column"), element("dd", "", columns.first_frame),
        element("dt", "", "Last frame column"), element("dd", "", columns.last_frame),
      );
    }
    details.append(element("summary", "", "View shot list source"), identifiers);
    overview.append(details);
  }
  if (record.contract || typeof record.requirements_text === "string") {
    const requirements = element("details", "saved-requirements");
    const download = element("a", "button button-secondary", "Download requirements JSON");
    download.href = `/api/runs/${encodeURIComponent(record.id)}/contract`;
    const content = record.contract ? JSON.stringify(record.contract, null, 2) : record.requirements_text;
    const json = element("pre", "saved-requirements-json", content);
    json.tabIndex = 0;
    json.setAttribute("aria-label", "Saved requirements JSON");
    requirements.append(element("summary", "", "View saved requirements"));
    if (record.contract) requirements.append(expectedChecks(record.contract));
    if (record.requirements_sha256) {
      const details = element("dl", "check-list");
      details.append(
        element("dt", "", "File fingerprint"),
        element("dd", "", record.requirements_sha256),
      );
      requirements.append(details);
    }
    requirements.append(json, download);
    overview.append(requirements);
  }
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

function handoffSection(id, title, status) {
  const section = element("section", "report-section");
  section.id = id;
  const header = element("div", "handoff-heading");
  const heading = element("h3", "", title);
  heading.id = `${id}-title`;
  section.setAttribute("aria-labelledby", heading.id);
  header.append(heading, status ? statusPill(status) : element("span", "status", "Skipped"));
  section.append(header);
  return section;
}

function packageEvidence(packageResult) {
  const section = handoffSection("package-integrity", "Package integrity", packageResult.status);
  const note = Object.hasOwn(packageNotes, packageResult.code) ? packageNotes[packageResult.code] : "See the package result details.";
  section.append(element("p", "evidence-note", note));

  const details = element("dl", "check-list package-details");
  for (const [label, value] of [
    ["Code", packageResult.code],
    ["Diagnostic", packageResult.diagnostic],
    ["BagIt version", packageResult.bagit_version],
    ["Validator version", packageResult.validator_version],
    ["Payload manifest", packageResult.payload_manifests.join(", ")],
    ["Manifest SHA-256", packageResult.payload_manifest_sha256],
  ]) {
    if (value) details.append(element("dt", "", label), element("dd", "", value));
  }
  section.append(details);
  return section;
}

function showReport(record) {
  const handoff = isHandoffReport(record.report);
  const delivery = handoff ? record.report.delivery : record.report;
  const { artifacts = [], sequences = [] } = delivery ?? {};
  const sections = document.createDocumentFragment();
  sections.append(reportOverview(record));
  if (handoff) {
    sections.append(packageEvidence(record.report.package));
    const outcome = handoffSection("delivery-conformance", "Delivery conformance", delivery?.status);
    if (!delivery) {
      outcome.append(element("p", "evidence-note", "Delivery checks begin after the package passes integrity validation."));
    }
    sections.append(outcome);
  }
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
  displayedRun = record;
  compareRunsButton.hidden = comparisonCandidates().length === 0;
  downloadReport.href = `/api/runs/${encodeURIComponent(record.id)}/download`;
  downloadReport.hidden = false;
  downloadHtmlReport.href = `/api/runs/${encodeURIComponent(record.id)}/html`;
  downloadHtmlReport.hidden = false;
  downloadEvidence.href = `/api/runs/${encodeURIComponent(record.id)}/evidence`;
  downloadEvidence.hidden = false;
  loadRunInputs.hidden = false;
  highlightSavedRun();
  reportTitle.focus();
  feedback(reportFeedback, `${record.report.contract_id} · ${statusNames[record.report.status]}`);
}

updateSetup();
loadProfiles();
loadShotLists();
const linkedRun = new URLSearchParams(window.location.search).get("run");
refreshSavedRuns().then(() => {
  if (linkedRun && /^[0-9a-f]{32}$/.test(linkedRun) && reportRequest === 0) {
    return openSavedRun(linkedRun);
  }
});
