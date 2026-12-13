import os
from pathlib import Path
import subprocess

import pytest

CHECK = Path(__file__).resolve().parents[1] / "scripts/check-mcp.mjs"

# Node runs these files in place of the OpenCode commands.
SERVE = """
const fs = require("node:fs")
const assert = require("node:assert/strict")
assert.deepEqual(process.argv.slice(2), ["--stdio", "--hostname", "127.0.0.1", "--port", "0"])
assert.ok(process.env.OPENCODE_PASSWORD.length >= 32)
assert.notEqual(process.env.OPENCODE_PASSWORD, "inherited")
fs.appendFileSync("events", "started\\n")
process.stdin.resume()
process.stdin.on("end", () => fs.appendFileSync("events", "stopped\\n"))
console.log(JSON.stringify({url: process.env.TEST_URL}))
"""

LIST = """
const fs = require("node:fs")
const assert = require("node:assert/strict")
assert.deepEqual(process.argv.slice(2), ["list", "--server", "http://127.0.0.1:43120"])
assert.ok(process.env.OPENCODE_PASSWORD.length >= 32)
const count = fs.readFileSync("events", "utf8").split("listed").length
fs.appendFileSync("events", "listed\\n")
if (process.env.TEST_CANCEL) {
  process.kill(process.ppid, "SIGTERM")
  setInterval(() => {}, 1000)
} else if (process.env.TEST_FAILURE) {
  console.log("✓ context7  connected")
  console.log("✗ gh_grep   failed: private detail")
  console.error("private detail")
} else if (count === 1) {
  console.log("No MCP servers configured")
} else if (count === 2) {
  console.log("✓ context7  connected\\n○ gh_grep   pending")
} else {
  console.log("✓ context7  connected\\n✓ gh_grep   connected")
}
"""


def check(tmp_path: Path, **environment: str) -> subprocess.CompletedProcess[str]:
    (tmp_path / "serve").write_text(SERVE)
    (tmp_path / "mcp").write_text(LIST)
    return subprocess.run(
        ["node", str(CHECK), "node", "context7", "gh_grep"],
        cwd=tmp_path, timeout=6, text=True, capture_output=True,
        env={**os.environ, "OPENCODE_PASSWORD": "inherited",
             "TEST_URL": "http://127.0.0.1:43120", **environment},
    )


def test_waits_for_all_transports_on_one_server(tmp_path: Path) -> None:
    result = check(tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "events").read_text().splitlines() == [
        "started", "listed", "listed", "listed", "stopped"]


def test_terminal_failure_reports_server_and_closes_session(tmp_path: Path) -> None:
    result = check(tmp_path, TEST_FAILURE="1")
    assert result.returncode == 1
    assert "gh_grep" in result.stderr and "failed" in result.stderr
    assert "private detail" not in result.stdout + result.stderr
    assert (tmp_path / "events").read_text().splitlines() == ["started", "listed", "stopped"]


def test_cancellation_during_query_closes_session(tmp_path: Path) -> None:
    result = check(tmp_path, TEST_CANCEL="1")
    assert result.returncode == 1
    assert (tmp_path / "events").read_text().splitlines() == ["started", "listed", "stopped"]


@pytest.mark.parametrize("url", ["http://127.0.0.1:0", "http://127.0.0.1:65536", "http://example.com:43120"])
def test_invalid_server_is_closed_before_polling(tmp_path: Path, url: str) -> None:
    result = check(tmp_path, TEST_URL=url)
    assert result.returncode == 1
    assert (tmp_path / "events").read_text().splitlines() == ["started", "stopped"]
