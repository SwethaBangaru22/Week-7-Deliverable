// Runs a Python module inside services/parser/.venv on any OS.
//   node scripts/parser.mjs pytest
//   node scripts/parser.mjs uvicorn app.main:app --reload --port 8000
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";

const cwd = path.join(import.meta.dirname, "..", "services", "parser");
const python = path.join(cwd, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");

if (!existsSync(python)) {
  console.error(`No venv at ${path.dirname(path.dirname(python))}. Create it first:
  cd services/parser && python -m venv .venv && <venv python> -m pip install -e ".[dev]"`);
  process.exit(1);
}

const result = spawnSync(python, ["-m", ...process.argv.slice(2)], { cwd, stdio: "inherit" });
process.exit(result.status ?? 1);
