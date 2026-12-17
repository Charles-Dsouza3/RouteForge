# RouteForge Data Analyst

Sign in and choose Data Analyst beside Chat and Agent. Choose the sample store, import a file or connect to a configured view. The sample contains order items. For total paid revenue, sum Revenue and filter Status to paid. The answer is 15,000 cents. Use a distinct count of Order for order counts.

CSV files should use UTF-8 and a header row. Excel workbooks use XLSX. Choose a sheet or regular SQLite table from the selector. Use at most 8 MB, 10,000 rows and 80 columns. Avoid binary data. Work on copies from trusted sources. Excel formulas need saved results. Column names must be unique. Use ISO dates for month and year grouping.

The browser runs SQLite in a worker. Only questions and column names and types go to the AI planner via Render. Do not include secrets in headers or questions. The model proposes a calculation, never executable SQL. The local engine validates columns, binds filter values and generates a single aggregate with an optional group and filter. Inspect SQL to check the interpretation. No raw uploads are stored in history. Leaving the workspace clears the session.

Charts show up to 30 non-null results. Table and CSV use the query limit (up to 200). Quality checks and dataset insights use all rows. The cleaning action trims whitespace and removes duplicates in a working copy. Use Data to export it. Report downloads a CSV containing results, insights and query details. Print offers PDF through the browser.

## Read-only PostgreSQL and MySQL

A deployment operator can configure one view per engine for a specific username. Use a separate database role with SELECT on just that view. Ensure the view is small, has no sensitive columns and uses a trusted TLS certificate. The backend only reads from the configured table or view. No model-generated queries run on the server database.

Set these private variables in the Render service environment. Replace POSTGRES with MYSQL for MySQL.

| Key | Value |
| --- | --- |
| ANALYST_POSTGRES_URL | PostgreSQL connection URL with read-only credentials, or a mysql://user:password@host:3306/database URL for MySQL |
| ANALYST_POSTGRES_TABLE | Simple unquoted table or view name in the default schema |
| ANALYST_POSTGRES_OWNER | Exact RouteForge account username, not the display name |
| ANALYST_POSTGRES_CODE | Separate high-entropy random access code of at least 20 characters |

Redeploy and use Connect with that account and access code. Rotate the code when changing owners or deleting the account. Never use the RouteForge account database credentials for analytics. Snapshots are limited to 10,000 rows, 80 fields and about 3 MB serialized. Load again to refresh. A snapshot travels from the configured database through Render to the signed-in browser. It is never included in model requests.

