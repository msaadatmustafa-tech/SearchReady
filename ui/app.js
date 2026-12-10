"use strict";

const element = id => document.getElementById(id);
const publicDemo = document.documentElement.dataset.mode === "sample";
const commerce = document.documentElement.dataset.product === "commerce";
const pageSize = 30;
const form = element("analysis");
let report;
let rows = [];
let page = 0;

const columns = commerce
    ? ["SKU", "Units / month", "Baseline profit", "Scenario profit", "Margin %", "Break-even", "Target price", "Monthly impact", "Decision"]
    : ["Page", "Severity", "Rule", "Evidence", "State"];
const status = (message, error = false) => {
    element("status").textContent = message;
    element("status").classList.toggle("error", error);
};

function scenario() {
    const data = {};
    for (const key of ["price_multiplier", "shipping_multiplier", "ad_pct_delta", "return_pct_delta", "fee_refund_pct"]) {
        const input = element(key);
        if (!input.checkValidity()) throw new Error("Check the scenario assumptions and try again.");
        data[key] = input.value;
    }
    return data;
}

async function input() {
    if (commerce) {
        const file = element("files").files[0];
        if (!file || file.size > 10_000_000) throw new Error("Choose a catalog CSV up to 10 MB.");
        return {csv: await readUtf8(file), scenario: scenario()};
    }
    const selection = [...element("files").files].filter(file => /\.html?$/i.test(file.name));
    if (!selection.length || selection.length > 2_000 || selection.reduce((sum, file) => sum + file.size, 0) > 30_000_000) {
        throw new Error("Choose a folder with 1–2,000 HTML files and up to 30 MB of HTML.");
    }
    const baseline = element("baseline").files[0];
    if (baseline && baseline.size > 16_000_000) throw new Error("A baseline can be up to 16 MB.");
    return {
        files: await Promise.all(selection.map(async file => ({
            path: file.webkitRelativePath.split("/").slice(1).join("/"),
            html: await readUtf8(file),
        }))),
        baseline: baseline ? JSON.parse(await readUtf8(baseline)) : null,
    };
}

async function readUtf8(file) {
    try {
        return new TextDecoder("utf-8", {fatal: true}).decode(await file.arrayBuffer());
    } catch {
        throw new Error("Choose a valid UTF-8 file: " + file.name);
    }
}

async function responseJson(response) {
    let data;
    try {
        data = await response.json();
    } catch {
        throw new Error("The workspace returned an invalid response.");
    }
    if (!response.ok) throw new Error(data.error || "The workspace request failed.");
    return data;
}

async function run(useSample) {
    if (publicDemo) {
        const filename = commerce && element("preset").value === "baseline" ? "demo-neutral.json" : "demo.json";
        return responseJson(await fetch("./" + filename));
    }
    const payload = useSample ? (commerce ? {scenario: scenario()} : {}) : await input();
    const token = await responseJson(await fetch("/token"));
    return responseJson(await fetch(useSample ? "/api/sample" : "/api/run", {
        method: "POST",
        headers: {"Content-Type": "application/json", "X-Local-Token": token.token},
        body: JSON.stringify(payload),
    }));
}

function rowValues(item) {
    if (commerce) {
        const value = item.scenario;
        return [item.sku, item.units, item.base.profit, value.profit, value.margin_pct,
            value.break_even, value.target_price, item.monthly_delta, value.decision];
    }
    return [item.path, item.severity, item.rule, item.detail, item.state];
}

function totals() {
    return commerce
        ? [["SKUs", report.sku_count], ["Baseline monthly profit", report.base_monthly_profit],
            ["Scenario monthly profit", report.scenario_monthly_profit], ["Monthly impact", report.monthly_delta],
            ["Loss SKUs", report.loss_skus]]
        : [["Pages", report.pages], ["Internal links", report.links], ["Errors", report.summary.error || 0],
            ["New findings", report.new_count], ["Resolved", report.resolved_count]];
}

function render() {
    const filter = element("category").value;
    const query = element("query").value.trim().toLowerCase();
    const filtered = rows.filter(row => (!filter || row.category === filter) && (!query || row.search.includes(query)));
    const lastPage = Math.max(0, Math.ceil(filtered.length / pageSize) - 1);
    page = Math.min(page, lastPage);
    const start = page * pageSize;
    element("count").textContent = filtered.length ? (start + 1) + "–" + Math.min(start + pageSize, filtered.length) + " of " + filtered.length : "No matching results";
    element("previous").disabled = page === 0;
    element("next").disabled = page >= lastPage;
    const body = element("table").tBodies[0];
    body.replaceChildren();
    for (const row of filtered.slice(start, start + pageSize)) {
        const line = body.insertRow();
        for (const value of row.values) line.insertCell().textContent = value ?? "—";
    }
    if (!filtered.length) {
        const cell = body.insertRow().insertCell();
        cell.colSpan = columns.length;
        cell.textContent = rows.length ? "Change the filters to see more results." : "No findings for this snapshot.";
    }
}

function show(data) {
    report = data;
    rows = (commerce ? data.products : data.findings).map(item => {
        const values = rowValues(item);
        return {values, category: commerce ? item.scenario.decision : item.severity, search: values.join(" ").toLowerCase()};
    });
    element("metrics").replaceChildren(...totals().map(([name, value]) => {
        const pair = document.createElement("dl");
        const label = document.createElement("dt");
        const number = document.createElement("dd");
        label.textContent = name;
        number.textContent = value;
        pair.append(label, number);
        return pair;
    }));
    element("summary").hidden = false;
    element("results").hidden = false;
    element("query").value = "";
    element("category").value = "";
    page = 0;
    render();
}

async function analyze(useSample) {
    element("run").disabled = true;
    element("sample").disabled = true;
    element("summary").hidden = true;
    element("results").hidden = true;
    report = undefined;
    status(useSample ? "Loading sample data…" : "Analyzing inputs…");
    try {
        show(await run(useSample));
        status(useSample ? "Sample report ready. Try a filter or export." : "Report ready.");
    } catch (error) {
        status(error.message, true);
    } finally {
        element("run").disabled = false;
        element("sample").disabled = false;
    }
}

function csvValue(value) {
    let text = String(value ?? "");
    if (/^[\s\p{Cc}\p{Cf}]*[=+@-]/u.test(text.normalize("NFKC")) &&
            !/^-?[0-9]+(?:\.[0-9]+)?$/.test(text)) {
        text = "'" + text;
    }
    return '"' + text.replaceAll('"', '""') + '"';
}

function download(file, content, mime) {
    const url = URL.createObjectURL(new Blob([content], {type: mime}));
    const link = document.createElement("a");
    link.href = url;
    link.download = file;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

for (const name of columns) {
    const column = document.createElement("th");
    column.scope = "col";
    column.textContent = name;
    element("table").tHead.rows[0].append(column);
}

form.addEventListener("submit", event => {
    event.preventDefault();
    analyze(false);
});
element("sample").addEventListener("click", () => analyze(true));
for (const control of [element("query"), element("category")]) {
    control.addEventListener("input", () => { page = 0; render(); });
}
element("previous").addEventListener("click", () => { page--; render(); });
element("next").addEventListener("click", () => { page++; render(); });
element("json").addEventListener("click", () => download("report.json", JSON.stringify(report, null, 2) + "\n", "application/json"));
element("csv").addEventListener("click", () => {
    const entries = [columns, ...rows.map(row => row.values)];
    const contents = entries.map(row => row.map(csvValue).join(",")).join("\r\n") + "\r\n";
    download(commerce ? "scenario.csv" : "findings.csv", "\uFEFF" + contents, "text/csv;charset=utf-8");
});
if (publicDemo) {
    element("local-options").hidden = true;
    element("run").hidden = true;
    element("public-options").hidden = false;
    analyze(true);
}
