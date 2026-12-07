// Sound Equipment tab: the behaviour Excel gives the workbook for free --
// accounting-format numbers, the SUM totals, sheet tabs, the name box and
// formula bar, and blank rows below the data.

const ACCOUNTING = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

function columnLetter(index) {
  let n = index + 1;
  let s = "";
  while (n > 0) {
    s = String.fromCharCode(65 + ((n - 1) % 26)) + s;
    n = Math.floor((n - 1) / 26);
  }
  return s;
}

function cellAddress(td) {
  let col = 0;
  for (let el = td.previousElementSibling; el; el = el.previousElementSibling) {
    if (el.tagName === "TD") col += el.colSpan;
  }
  return columnLetter(col) + td.parentElement.firstElementChild.textContent;
}

function cellAt(table, address) {
  for (const td of table.querySelectorAll("tbody td")) {
    if (cellAddress(td) === address) return td;
  }
  return null;
}

// _($* #,##0.00_);_($* (#,##0.00);_($* "-"??_);_(@_)
function renderAccounting(td, value) {
  const text =
    value === 0
      ? "-  "
      : value < 0
        ? `(${ACCOUNTING.format(-value)})`
        : ACCOUNTING.format(value);
  td.innerHTML = `<div class="acct"><span>$</span><span>${text}</span></div>`;
}

function evaluateSheet(table) {
  for (const td of table.querySelectorAll("td[data-v]")) {
    if (td.dataset.v !== "") renderAccounting(td, Number(td.dataset.v));
  }
  for (const td of table.querySelectorAll("td[data-sum]")) {
    const [from, to] = td.dataset.sum.split(":");
    const col = from.replace(/\d+/, "");
    let total = 0;
    for (
      let r = Number(from.slice(col.length));
      r <= Number(to.slice(col.length));
      r++
    ) {
      total += Number(cellAt(table, col + r)?.dataset.v || 0);
    }
    td.dataset.v = String(total);
    renderAccounting(td, total);
  }
}

function padRows(sheet) {
  const tbody = sheet.querySelector("tbody");
  const columns = sheet.querySelectorAll("thead th").length - 1;
  for (let r = tbody.rows.length + 1; r <= Number(sheet.dataset.rows); r++) {
    const tr = tbody.insertRow();
    tr.innerHTML = `<th>${r}</th>${"<td></td>".repeat(columns)}`;
  }
}

const namebox = document.getElementById("namebox");
const formula = document.getElementById("formula");
let selected = null;

function select(td) {
  selected?.classList.remove("sel");
  selected = td;
  td.classList.add("sel");
  namebox.value = cellAddress(td);
  formula.value = td.dataset.f || td.dataset.v || td.textContent.trim();
}

for (const sheet of document.querySelectorAll(".sheet")) {
  const table = sheet.querySelector("table");
  evaluateSheet(table);
  padRows(sheet);
  table.addEventListener("click", (event) => {
    const td = event.target.closest("td");
    if (td) select(td);
  });
}

for (const tab of document.querySelectorAll(".tabs button")) {
  tab.addEventListener("click", () => {
    for (const t of document.querySelectorAll(".tabs button")) {
      t.classList.toggle("active", t === tab);
    }
    for (const s of document.querySelectorAll(".sheet")) {
      s.classList.toggle("active", s.id === tab.dataset.sheet);
    }
    selected?.classList.remove("sel");
    selected = null;
    namebox.value = "A1";
    formula.value = "";
  });
}
