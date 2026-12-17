import init from "sql.js";
import wasm from "sql.js/dist/sql-wasm-browser.wasm?url";
import Papa from "papaparse";
import readExcel, { readSheetNames } from "read-excel-file/web-worker";

const quote = (x) => '"' + x.replaceAll('"', '""') + '"';
const sample = [
  [
    "Date",
    "Order",
    "City",
    "Product",
    "Category",
    "Status",
    "Units",
    "Revenue",
  ],
  ["2023-12-31", 101, "Pune", "Mug", "Home", "paid", 1, 1200],
  ["2023-12-31", 101, "Pune", "Tea", "Food", "paid", 2, 1200],
  ["2024-01-01", 102, "Goa", "Lamp", "Home", "pending", 1, 3000],
  ["2024-01-10", 103, "Pune", "Coffee", "Food", "paid", 2, 2400],
  ["2024-02-01", 104, "Pune", "Lamp", "Home", "cancelled", 2, 6000],
  ["2024-02-29", 105, "", "Tea", "Food", "paid", 5, 3000],
  ["2024-03-01", 106, "Goa", "Mug", "Home", "paid", 2, 2400],
  ["2024-03-01", 106, "Goa", "Coffee", "Food", "paid", 1, 1200],
  ["2024-03-01", 107, "Delhi", "Tea", "Food", "pending", 1, 600],
  ["2024-03-12", 108, "Pune", "Coffee", "Food", "paid", 3, 3600],
];
let SQL, db, columns, raw;
function check(ok, msg) {
  if (!ok) throw Error(msg);
}
async function read({ file, sheet, data }) {
  if (!file) return { data: data || sample, sheets: [] };
  check(file.size <= 8 * 1024 ** 2, "Choose a file up to 8 MB.");
  if (/\.xlsx$/i.test(file.name)) {
    const bytes = await file.arrayBuffer();
    const sheets = await readSheetNames(bytes);
    return { sheets, data: await readExcel(bytes, { sheet: sheet || 1 }) };
  }
  if (/\.(sqlite3?|db)$/i.test(file.name)) {
    const src = new SQL.Database(new Uint8Array(await file.arrayBuffer()));
    try {
      src.run("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON");
      const sheets =
        src
          .exec(
            "SELECT name FROM sqlite_schema WHERE type='table' AND rootpage>0 AND name NOT LIKE 'sqlite_%' ORDER BY name",
          )[0]
          ?.values.flat() || [];
      check(
        sheets.includes(sheet || sheets[0]),
        "Select a regular SQLite table.",
      );
      const result = src.exec(
        "SELECT * FROM " + quote(sheet || sheets[0]) + " LIMIT 10001",
      )[0];
      check(result, "Table has no rows.");
      return { sheets, data: [result.columns, ...result.values] };
    } finally {
      src.close();
    }
  }
  check(/\.csv$/i.test(file.name), "Use CSV, XLSX, SQLite or DB.");
  const parsed = Papa.parse(await file.text(), { skipEmptyLines: "greedy" });
  check(
    !parsed.errors.some((e) => e.type === "Quotes"),
    "Check quotation marks in the CSV.",
  );
  return { data: parsed.data, sheets: [] };
}
function prepare(data, clean) {
  check(
    data.length > 1 && data.length <= 10001 && data[0].length <= 80,
    "Use 1–10,000 data rows and up to 80 columns.",
  );
  const headers = data[0].map(
    (v, i) => String(v ?? "").trim() || "Field " + (i + 1),
  );
  check(
    headers.every((h) => h.length <= 120 && !h.includes("\0")) &&
      new Set(headers.map((x) => x.toLowerCase())).size === headers.length,
    "Provide short, unique column names.",
  );
  let rows = data.slice(1).map((row) => {
    check(
      row.length <= headers.length,
      "A row has more fields than the header.",
    );
    return headers.map((_, i) => {
      const v = row[i];
      check(!(v instanceof Uint8Array), "Binary columns are unsupported.");
      if (v instanceof Date) return v.toISOString().slice(0, 10);
      let text = String(v ?? "");
      check(
        text.length <= 16000 && !text.includes("\0"),
        "Use shorter text cells without null bytes.",
      );
      if (!text.trim()) return null;
      return clean ? text.trim() : text;
    });
  });
  const unique = new Map(rows.map((r) => [JSON.stringify(r), r]));
  if (clean) rows = [...unique.values()];
  const fields = headers.map((name, i) => {
    const vals = rows.map((r) => r[i]).filter((v) => v !== null);
    const numeric = vals.filter(
      (v) =>
        /^[+-]?(?:0|[1-9]\d*)(?:\.\d+)?(?:e[+-]?\d+)?$/i.test(v.trim()) &&
        Number.isFinite(+v) &&
        Math.abs(+v) <= Number.MAX_SAFE_INTEGER,
    ).length;
    const kind =
      vals.length && numeric === vals.length
        ? "number"
        : vals.length && vals.every((v) => /^\d{4}-\d\d-\d\d/.test(v))
          ? "date"
          : "text";
    if (kind === "number")
      for (const row of rows) if (row[i] !== null) row[i] = +row[i];
    return {
      name,
      kind,
      missing: rows.length - vals.length,
      unique: new Set(vals).size,
      mixed: numeric > 0 && numeric < vals.length,
      spaces: vals.some((v) => v !== v.trim()),
    };
  });
  const next = new SQL.Database();
  next.run(
    "CREATE TABLE dataset (" +
      fields
        .map((c) => quote(c.name) + (c.kind === "number" ? " REAL" : " TEXT"))
        .join(",") +
      ")",
  );
  const stmt = next.prepare(
    "INSERT INTO dataset VALUES (" + headers.map(() => "?").join(",") + ")",
  );
  next.run("BEGIN");
  for (const r of rows) stmt.run(r);
  stmt.free();
  next.run("COMMIT; PRAGMA query_only=ON");
  db?.close();
  db = next;
  columns = fields;
  return { rows, columns, duplicates: rows.length - unique.size };
}
function query(p) {
  const col = (n) => {
    check(
      columns.some((c) => c.name === n),
      "Unknown field.",
    );
    return quote(n);
  };
  check(
    ["sum", "min", "max", "avg", "distinct", "count"].includes(p.operation),
    "Invalid operation.",
  );
  const measure =
    p.operation === "count"
      ? "COUNT(*)"
      : p.operation === "distinct"
        ? "COUNT(DISTINCT " + col(p.metric) + ")"
        : p.operation.toUpperCase() + "(" + col(p.metric) + ")";
  let group = p.group ? col(p.group) : "'All rows'";
  if (p.period)
    group = "substr(" + group + ",1," + (p.period === "year" ? 4 : 7) + ")";
  let sql =
    "SELECT " + group + " AS dimension, " + measure + " AS result FROM dataset";
  const params = [];
  if (p.filter) {
    check(
      ["=", "!=", ">", "<", ">=", "<="].includes(p.comparison),
      "Unsupported filter.",
    );
    sql += " WHERE " + col(p.filter) + " " + p.comparison + " ? COLLATE NOCASE";
    params.push(p.value);
  }
  if (p.group)
    sql +=
      " GROUP BY 1 ORDER BY " +
      (p.sort === "label"
        ? "1"
        : p.sort === "lowest"
          ? "2 ASC, 1"
          : "2 DESC, 1");
  const limit = Number(p.limit);
  check(
    Number.isInteger(limit) && limit > 0 && limit <= 200,
    "Use a limit from 1 to 200.",
  );
  const result = db.exec(sql + " LIMIT " + limit, params);
  return {
    sql: sql + " LIMIT " + limit,
    params,
    values: result[0]?.values || [],
  };
}
self.onmessage = async ({ data: msg }) => {
  try {
    SQL ??= await init({ locateFile: () => wasm });
    if (msg.plan) return postMessage(query(msg.plan));
    const input = msg.restore ? raw : await read(msg);
    const profile = prepare(input.data, msg.clean);
    raw = input;
    postMessage({ ...profile, sheets: input.sheets });
  } catch (e) {
    postMessage({ error: e.message || "Could not parse this dataset." });
  }
};
