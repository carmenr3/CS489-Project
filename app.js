/* StayScope: frontend for the four Flask endpoints already defined in app.py.
   No mock data, no additional filtering, and no client-side reordering. */

const PAGE_SIZE = 50; // Display pagination only; the API returns all matching records.
const queryIds = ["1", "2", "5", "6"];
let activeQuery = "1";
const state = Object.fromEntries(queryIds.map(id => [id, {
  records: null, status: "idle", message: "", elapsedMs: null, page: 1
}]));

const columns = {
  "1": [
    ["name", "Name"],
    ["neighbourhood", "Neighbourhood"],
    ["room_type", "Room type"],
    ["accommodates", "Guests"],
    ["property_type", "Property type"],
    ["amenities", "Amenities", "long"],
    ["price", "Price / night", "money"],
    ["review_scores_rating", "Avg. rating", "rating"],
    ["listing_id", "Listing ID"]
  ],
  "2": [
    ["city", "City"],
    ["neighbourhood", "Neighbourhood"]
  ],
  "5": [
    ["city", "City"],
    ["year", "Year"],
    ["total_reviews", "December reviews"]
  ],
  "6": [
    ["listing_name", "Listing name"],
    ["listing_url", "Listing URL", "url"],
    ["description", "Description", "long"],
    ["host_name", "Host name"],
    ["reviewer_name", "Reviewer name"],
    ["previously_booked", "Previously booked", "boolean"],
    ["minimum_nights", "Min. nights"],
    ["maximum_nights", "Max. nights"]
  ]
};

const $ = id => document.getElementById(id);

function selectQuery(id) {
  if (!queryIds.includes(id)) return;
  activeQuery = id;
  for (const key of queryIds) {
    const selected = key === id;
    const tab = $("tab-" + key);
    tab.classList.toggle("is-active", selected);
    tab.setAttribute("aria-selected", selected ? "true" : "false");
    tab.tabIndex = selected ? 0 : -1;
    $("panel-" + key).hidden = !selected;
  }
  render();
}

function getUrl(id) {
  if (id === "1") {
    const checkIn = $("checkIn").value;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(checkIn)) throw new Error("Choose a valid check-in date.");
    return `/api/available-listings?${new URLSearchParams({check_in: checkIn})}`;
  }
  if (id === "2") {
    const selected = $("searchMonth").value;
    if (!/^\d{4}-\d{2}$/.test(selected)) throw new Error("Choose a month and year.");
    const [year, month] = selected.split("-");
    return `/api/empty-neighbourhoods?${new URLSearchParams({year, month: String(Number(month))})}`;
  }
  if (id === "5") return "/api/december-reviews";
  if (id === "6") return "/api/rebook-recommendations";
  throw new Error("Unknown query");
}

async function runQuery(id) {
  const record = state[id];
  let url;
  try {
    url = getUrl(id);
  } catch (error) {
    record.status = "error";
    record.message = error.message;
    record.records = null;
    record.elapsedMs = null;
    render();
    return;
  }

  record.status = "loading";
  record.message = "Query running against MongoDB…";
  record.records = null;
  record.elapsedMs = null;
  record.page = 1;
  $("form-" + id).querySelector(".run-button").disabled = true;
  render();

  const began = performance.now();
  try {
    const response = await fetch(url, {headers: {Accept: "application/json"}});
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      throw new Error(payload?.error || `Request failed (HTTP ${response.status})`);
    }
    if (!Array.isArray(payload)) {
      throw new Error("Unexpected API response: expected a JSON array.");
    }
    record.records = payload;
    record.status = "success";
    record.message = payload.length
      ? `Query completed successfully. ${payload.length.toLocaleString()} record(s) returned.`
      : "Query completed successfully, but returned 0 records. Try a date/month covered by your data.";
    record.elapsedMs = Math.round(performance.now() - began);
  } catch (error) {
    record.status = "error";
    record.message = `Query failed: ${error.message}. Check the Flask terminal if you need more details.`;
    record.records = null;
    record.elapsedMs = Math.round(performance.now() - began);
  } finally {
    $("form-" + id).querySelector(".run-button").disabled = false;
    if (activeQuery === id) render();
  }
}

function displayText(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function cellFor(value, kind, columnKey) {
  const td = document.createElement("td");
  if (columnKey === "name" || columnKey === "listing_name") td.className = "cell-primary";
  if (kind === "money") {
    const n = Number(value);
    td.textContent = value == null || value === "" || !Number.isFinite(n)
      ? "—" : new Intl.NumberFormat("en-US", {style: "currency", currency: "USD"}).format(n);
    td.classList.add("cell-compact");
  } else if (kind === "rating") {
    const n = Number(value);
    td.textContent = value == null || value === "" || !Number.isFinite(n) ? "—" : n.toFixed(2);
    td.classList.add("cell-rating");
  } else if (kind === "long") {
    td.classList.add("cell-details");
    if (value === null || value === undefined || value === "") {
      td.textContent = "—";
    } else {
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = columnKey === "amenities" ? "View amenities" : "View description";
      const content = document.createElement("div");
      content.className = "long-value";
      content.textContent = displayText(value); // Deliberately displays stored data as text.
      details.append(summary, content);
      td.append(details);
    }
  } else if (kind === "boolean") {
    const span = document.createElement("span");
    const yes = value === true;
    span.className = "boolean " + (yes ? "yes" : "no");
    span.textContent = value == null ? "—" : yes ? "Yes" : "No";
    td.append(span);
  } else if (kind === "url") {
    const text = displayText(value);
    try {
      const url = new URL(text);
      if (url.protocol !== "https:" && url.protocol !== "http:") throw new Error("Invalid URL");
      const anchor = document.createElement("a");
      anchor.href = url.href;
      anchor.target = "_blank";
      anchor.rel = "noopener noreferrer";
      anchor.textContent = "Open listing";
      anchor.title = text;
      td.append(anchor);
    } catch {
      td.textContent = text;
    }
  } else {
    td.textContent = displayText(value);
  }
  return td;
}

function renderTable(id, record) {
  const data = record.records || [];
  const cols = columns[id];
  const maxPages = Math.max(1, Math.ceil(data.length / PAGE_SIZE));
  record.page = Math.max(1, Math.min(record.page, maxPages));
  const start = (record.page - 1) * PAGE_SIZE;
  const slice = data.slice(start, start + PAGE_SIZE);

  const headRow = document.createElement("tr");
  for (const [, title] of cols) {
    const th = document.createElement("th");
    th.scope = "col";
    th.textContent = title;
    headRow.append(th);
  }
  $("tableHead").replaceChildren(headRow);

  const body = document.createDocumentFragment();
  for (const row of slice) {
    const tr = document.createElement("tr");
    for (const [key, , kind] of cols) tr.append(cellFor(row[key], kind, key));
    body.append(tr);
  }
  $("tableBody").replaceChildren(body);
  $("tableWrap").hidden = false;
  $("pagination").hidden = data.length <= PAGE_SIZE;
  $("pageSummary").textContent = `Showing ${start + 1}–${Math.min(start + PAGE_SIZE, data.length)} of ${data.length.toLocaleString()} records`;
  $("pageNumber").textContent = `Page ${record.page} / ${maxPages}`;
  $("prevPage").disabled = record.page === 1;
  $("nextPage").disabled = record.page === maxPages;
}

function render() {
  const current = state[activeQuery];
  const feedback = $("feedback");
  const rows = current.records;
  $("rowCount").textContent = Array.isArray(rows) ? rows.length.toLocaleString() : "—";
  $("runtime").textContent = current.elapsedMs === null ? "" : `${(current.elapsedMs / 1000).toFixed(2)} s · HTTP response`;

  feedback.className = "feedback";
  feedback.classList.toggle("success", current.status === "success");
  feedback.classList.toggle("error", current.status === "error");
  feedback.classList.toggle("loading", current.status === "loading");
  const text = current.status === "idle"
    ? `Click Run Query ${activeQuery} to call your Flask endpoint.` : current.message;
  feedback.textContent = text;
  feedback.hidden = false;
  $("tableWrap").hidden = true;
  $("pagination").hidden = true;
  if (current.status === "success" && rows.length > 0) {
    feedback.hidden = true;
    renderTable(activeQuery, current);
  }
}

document.querySelectorAll(".tab").forEach(tab => {
  tab.addEventListener("click", () => selectQuery(tab.dataset.query));
  tab.addEventListener("keydown", event => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const direction = event.key === "ArrowRight" ? 1 : -1;
    const next = queryIds[(queryIds.indexOf(activeQuery) + direction + queryIds.length) % queryIds.length];
    selectQuery(next);
    $("tab-" + next).focus();
  });
});

queryIds.forEach(id => {
  $("form-" + id).addEventListener("submit", event => {
    event.preventDefault();
    runQuery(id);
  });
});

$("prevPage").addEventListener("click", () => {state[activeQuery].page--; render();});
$("nextPage").addEventListener("click", () => {state[activeQuery].page++; render();});
render();
