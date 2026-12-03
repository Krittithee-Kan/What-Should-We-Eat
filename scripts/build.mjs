// The UI is static and needs no bundler. Validate the Python function and web JS.
import { readdirSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { python, root } from "./python.mjs";

function check(command, args) {
  const result = spawnSync(command, args, { cwd: root, stdio: "inherit" });
  if (result.error || result.status !== 0) {
    console.error("Build validation failed. Install Python requirements and retry.");
    process.exit(result.status || 1);
  }
}

check(python, ["-m", "compileall", "-q", "app", "api", "database", "scripts"]);
console.log("Python application and Vercel entrypoint compiled.");
const scripts = readdirSync(new URL("../web/", import.meta.url)).filter(name => name.endsWith(".js"));
for (const name of scripts) check(process.execPath, ["--check", `web/${name}`]);
console.log(`JavaScript syntax passed (${scripts.length} application files).`);
check(python, ["-c", "from database.cloud_setup import schema_sql, seed_sql; schema_sql(); seed_sql()"]);
console.log("Database schema and catalog checksum validated.");
console.log("Build passed: static web/ assets and Python api/index.py are ready for Vercel.");
