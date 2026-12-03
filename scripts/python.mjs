// Pass Neon dotenv values to Python without exposing them in command arguments.
import { existsSync, readFileSync } from "node:fs";
import { spawn } from "node:child_process";
import { parseEnv } from "node:util";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";

export const root = fileURLToPath(new URL("../", import.meta.url));
export const python = process.env.PYTHON || (
  existsSync(resolve(root, ".venv/bin/python")) ? resolve(root, ".venv/bin/python") : "python3"
);

export function appEnvironment() {
  const local = {};
  for (const name of [".env", ".env.local"]) {
    const path = resolve(root, name);
    if (existsSync(path)) Object.assign(local, parseEnv(readFileSync(path, "utf8")));
  }
  return { ...local, ...process.env };
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const child = spawn(python, process.argv.slice(2), {
    cwd: root, env: appEnvironment(), stdio: "inherit",
  });
  child.on("error", () => {
    console.error("Cannot start Python. Create .venv and install requirements.txt first.");
    process.exitCode = 1;
  });
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => child.kill(signal));
  }
  child.on("exit", (code) => { process.exitCode = code ?? 1; });
}
