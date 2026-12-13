// @ts-check
import { execFile, spawn } from "node:child_process"
import { randomBytes } from "node:crypto"
import { once } from "node:events"
import { createInterface } from "node:readline"
import { setTimeout as delay } from "node:timers/promises"
import { promisify } from "node:util"

const run = promisify(execFile)
const host = "127.0.0.1"
const deadlineMs = 30000
const pollMs = 300
const shutdownMs = 3000

/** @param {string} line */
function endpoint(line) {
  const { url } = JSON.parse(line)
  const match = typeof url === "string" && /^http:\/\/127\.0\.0\.1:([1-9]\d{0,4})$/.exec(url)
  if (!match || Number(match[1]) > 65535) {
    throw new Error("Invalid OpenCode endpoint")
  }
  return url
}

/** @typedef {{name: string, status: string}} McpStatus */

/** @param {string} output @param {string[]} names @returns {McpStatus[]} */
function statuses(output, names) {
  /** @type {Map<string, string>} */
  const rows = new Map()
  for (const line of output.split("\n")) {
    const match = /^[✓○⚠✗]\s+(\S+)\s+(connected|pending|needs authentication|failed|disabled)\b/.exec(line)
    if (match) rows.set(match[1], match[2])
  }
  return names.map(name => ({ name, status: rows.get(name) ?? "missing" }))
}

/** @param {string} binary @param {string[]} names */
async function check(binary, names) {
  const env = { ...process.env, OPENCODE_PASSWORD: randomBytes(32).toString("base64url") }
  const abort = new AbortController()
  const { signal } = abort
  const cancel = () => abort.abort()
  process.once("SIGINT", cancel)
  process.once("SIGTERM", cancel)
  const deadline = setTimeout(() => abort.abort("timeout"), deadlineMs)
  // Keep the same process alive while OpenCode initializes the directory's MCP servers.
  const server = spawn(binary, ["serve", "--stdio", "--hostname", host, "--port", "0"],
    { env, stdio: ["pipe", "pipe", "ignore"] })
  const stopped = new Promise(resolve => server.once("close", resolve))
  server.once("error", cancel)
  server.once("exit", cancel)
  const lines = createInterface({ input: server.stdout })
  let pending = names.join(", ")
  let stage = "start the private OpenCode server"
  try {
    const [line] = await once(lines, "line", { signal })
    const url = endpoint(line)
    stage = "check MCP connections"
    while (true) {
      const { stdout } = await run(binary, ["mcp", "list", "--server", url],
        { env, signal, killSignal: "SIGKILL" })
      const waiting = statuses(stdout, names).filter(row => row.status !== "connected")
      if (waiting.length === 0) return
      pending = waiting.map(row => row.name + " " + row.status).join(", ")
      if (waiting.some(row => !["pending", "missing"].includes(row.status))) {
        throw new Error("MCP initialization failed")
      }
      await delay(pollMs, undefined, { signal })
    }
  } catch {
    // CLI errors can include private connection details.
    const reason = signal.reason === "timeout" ? "Timed out trying to " : "Could not "
    throw new Error(reason + stage + " for " + pending)
  } finally {
    clearTimeout(deadline)
    lines.close()
    server.off("exit", cancel)
    server.stdin.end()
    const forceStop = setTimeout(() => server.kill("SIGKILL"), shutdownMs)
    const code = await stopped
    clearTimeout(forceStop)
    process.off("SIGINT", cancel)
    process.off("SIGTERM", cancel)
    if (!signal.aborted && code !== 0) throw new Error("Private OpenCode server did not shut down cleanly")
  }
}

const [binary, ...names] = process.argv.slice(2)
if (!binary || !names.length) {
  console.error("Usage: node check-mcp.mjs OPENCODE SERVER [SERVER ...]")
  process.exitCode = 2
} else {
  await check(binary, names).catch(error => {
    console.error(error.message)
    process.exitCode = 1
  })
}
