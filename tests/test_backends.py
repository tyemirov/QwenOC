from __future__ import annotations

import json
import os
import sys
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOCAL_MODEL = "lmstudio/qwen3.8-27b"

STUB_HELPER = r"""
import json
import os
from pathlib import Path
import sys

command, *arguments = sys.argv[1:]
log_path = Path(os.environ['TEST_CALL_LOG'])
with log_path.open('a') as log_file:
    log_file.write(json.dumps({'command': command, 'arguments': arguments}) + '\n')

if command == 'opencode':
    if arguments == ['--version']:
        print(os.environ.get('TEST_OPENCODE_VERSION', 'opencode v2.5.1'))
        sys.exit(0)
    config = json.loads(os.environ['OPENCODE_CONFIG_CONTENT'])
    record = {
        'arguments': arguments,
        'config': config,
        'config_file': os.environ['OPENCODE_CONFIG'],
        'config_dir': os.environ['OPENCODE_CONFIG_DIR'],
        'cwd': str(Path.cwd()),
    }
    Path(os.environ['TEST_OPENCODE_RECORD']).write_text(json.dumps(record))
    if arguments[:2] == ['debug', 'config']:
        # The external OpenCode process is a controlled boundary in these tests.
        # This does not qualify the live provider or OpenCode's config loader.
        def selection(value):
            provider, model = value.split('/', 1)
            model, separator, variant = model.partition('#')
            return {'providerID': provider, 'model': model, **({'variant': variant} if separator else {})}
        config['model'] = selection(config['model'])
        for agent in config['agents'].values():
            agent['model'] = selection(agent['model'])
        print(json.dumps([{'type': 'document', 'info': config}]))
    elif arguments[:2] == ['mcp', 'list']:
        print('context7 connected\ngh_grep connected')
    elif arguments[:1] == ['run']:
        print(json.dumps({'type': 'text', 'part': {'text': 'OK'}}))
    sys.exit(int(os.environ.get('TEST_OPENCODE_EXIT', '0')))

if command == 'sysctl':
    if os.environ.get('TEST_LOCAL_ALLOWED') != '1':
        sys.exit(91)
    print(64 * 1073741824)
elif command == 'uname':
    print('Darwin' if arguments == ['-s'] else 'arm64')
elif command == 'pgrep':
    if arguments == ['-x', 'Google Chrome']:
        print('4320')
    elif os.environ.get('TEST_PROCESS_COMMAND'):
        print('4321')
    else:
        sys.exit(1)
elif command == 'ps':
    print(os.environ['TEST_PROCESS_COMMAND'])
elif command == 'osascript':
    print(os.environ['TEST_CHROME_APP'])
elif command == 'gcloud':
    sys.exit(1)
elif command == 'lms':
    if os.environ.get('TEST_LOCAL_ALLOWED') != '1':
        sys.exit(92)
    variant = 'qwen/qwen3.8-27b@q8_0'
    if arguments[:1] == ['ls']:
        print(json.dumps([{
            'modelKey': variant if len(arguments) > 2 else 'qwen/qwen3.8-27b',
            'selectedVariant': variant,
            'format': 'gguf', 'quantization': {'name': 'Q8_0', 'bits': 8},
        }]))
    elif arguments[:1] == ['load']:
        Path(os.environ['TEST_LOCAL_LOADED']).write_text('loaded')
    elif arguments[:1] == ['unload']:
        Path(os.environ['TEST_LOCAL_LOADED']).unlink(missing_ok=True)
    elif arguments[:1] == ['ps']:
        print(json.dumps([{'identifier': 'qwen3.8-27b-gguf-q8-mtp',
                           'status': os.environ.get('TEST_MODEL_STATUS', 'idle')}]))
elif command == 'curl':
    if os.environ.get('TEST_LOCAL_ALLOWED') != '1':
        sys.exit(93)
    model_id = 'qwen3.8-27b-gguf-q8-mtp'
    if any('/api/v1/models' in argument for argument in arguments):
        loaded = Path(os.environ['TEST_LOCAL_LOADED']).exists()
        print(json.dumps({'models': [{
            'selected_variant': 'qwen/qwen3.8-27b@q8_0', 'format': 'gguf',
            'quantization': {'name': 'Q8_0', 'bits_per_weight': 8},
            'loaded_instances': [{'id': model_id, 'config': {
                'context_length': int(os.environ.get('TEST_MODEL_CONTEXT', '131072')), 'parallel': 1,
                'flash_attention': True, 'speculative_draft_mtp': True,
            }}] if loaded else [],
        }]}))
    else:
        print(json.dumps({'data': [{'id': model_id}]}))
else:
    sys.exit(94)
"""


class BackendLaunchTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="qwenoc-backend-")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.profile = self.directory / "profile with spaces"
        self.profile.mkdir()
        for source_path in PROJECT_ROOT.rglob("*"):
            if source_path.is_file() and not any(
                part in {".git", "__pycache__", "node_modules"}
                for part in source_path.parts
            ):
                relative_path = source_path.relative_to(PROJECT_ROOT)
                if source_path.name == ".env" or source_path.name.startswith(".env."):
                    continue
                destination = self.profile / relative_path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(source_path.read_bytes())
        self.target = self.directory / "target with spaces"
        self.target.mkdir()
        self.calls = self.directory / "calls.jsonl"
        self.record_path = self.directory / "opencode.json"
        self.helper = self.directory / "stub_helper.py"
        self.helper.write_text(STUB_HELPER)
        self.shell_environment = self.directory / "shell-environment.sh"
        functions = []
        for command in [
            "opencode",
            "lms",
            "sysctl",
            "uname",
            "pgrep",
            "ps",
            "osascript",
            "gcloud",
            "curl",
            "open",
            "brew",
        ]:
            functions.append(
                f'{command}() {{ "{sys.executable}" "$TEST_HELPER" {command} "$@"; }}\nexport -f {command}\n'
            )
        self.shell_environment.write_text("".join(functions))
        # Existing launchers check a resolved command path before shell dispatch.
        for command in ["opencode", "lms"]:
            (self.directory / command).symlink_to(
                shutil.which("true") or "/usr/bin/true"
            )
        self.environment = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("OPENCODE_", "QWENOC_", "BASH_FUNC_"))
        }
        self.environment.update(
            {
                "HOME": str(self.directory / "home"),
                "TMPDIR": str(self.directory),
                "BASH_ENV": str(self.shell_environment),
                "TEST_HELPER": str(self.helper),
                "TEST_CALL_LOG": str(self.calls),
                "TEST_OPENCODE_RECORD": str(self.record_path),
                "TEST_LOCAL_LOADED": str(self.directory / "local-loaded"),
            }
        )
        Path(self.environment["HOME"]).mkdir()

    def invoke(
        self, *arguments: str, command: str = "launch-coder.command"
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["/bin/bash", str(self.profile / command), *arguments],
            cwd=self.directory,
            env=self.environment,
            text=True,
            capture_output=True,
            timeout=15,
        )

    def record(self) -> dict:
        return json.loads(self.record_path.read_text())

    def calls_for(self, command: str) -> list[dict]:
        if not self.calls.exists():
            return []
        return [
            entry
            for line in self.calls.read_text().splitlines()
            if (entry := json.loads(line))["command"] == command
        ]

    def assert_no_local_calls(self) -> None:
        for command in ["lms", "sysctl", "pgrep", "curl", "open", "brew"]:
            self.assertEqual(self.calls_for(command), [], command)
        self.assertFalse((self.directory / "opencode-qwen3.8-27b.lock").exists())

    def test_removed_backend_is_rejected_by_all_entrypoints(self) -> None:
        for command in ["install.command", "doctor.command", "launch-coder.command",
                        "launch-opencode.command", "launch-bureaucrat.command"]:
            with self.subTest(command=command):
                result = self.invoke("--backend", "bedrock", command=command)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertFalse(self.record_path.exists())
                self.assert_no_local_calls()

    def test_local_does_not_source_dotenv(self) -> None:
        self.environment["TEST_LOCAL_ALLOWED"] = "1"
        (self.profile / "configs/.env").write_text("echo SHOULD_NOT_RUN; exit 88\n")
        result = self.invoke("--backend", "local", str(self.target))
        self.assertEqual(result.returncode, 0, result.stderr)
        record = self.record()
        self.assertEqual(record["config"]["model"], LOCAL_MODEL)
        self.assertEqual(record["config"]["agents"]["qwen-local"]["model"], LOCAL_MODEL + "#medium")
        self.assertNotIn("SHOULD_NOT_RUN", result.stdout)
        operations = [entry["arguments"][0] for entry in self.calls_for("lms")]
        self.assertIn("load", operations)
        self.assertIn("unload", operations)
        self.assertFalse((self.directory / "opencode-qwen3.8-27b.lock").exists())

    def test_explicit_local_selects_lm_studio(self) -> None:
        self.environment["TEST_LOCAL_ALLOWED"] = "1"
        result = self.invoke("--backend", "local", str(self.target))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.record()["config"]["model"], LOCAL_MODEL)

    def prepare_bureaucrat(self) -> None:
        chrome_app = self.directory / 'Chrome.app'
        chrome_bin = chrome_app / 'Contents/MacOS/Google Chrome'
        chrome_bin.parent.mkdir(parents=True)
        chrome_bin.symlink_to(shutil.which('true') or '/usr/bin/true')
        self.environment['TEST_CHROME_APP'] = str(chrome_app)
        with self.shell_environment.open('a') as output:
            output.write("awk() { if [[ \"$1\" == '{print $NF}' ]]; then printf '144.0.0\\n'; else command awk \"$@\"; fi; }\n")
        test_home = Path(self.environment['HOME'])
        files = {
            '.gmail-mcp/gcp-oauth.keys.json': {'installed': {}},
            '.config/google-drive-mcp/gcp-oauth.keys.json': {'installed': {}},
            '.gmail-mcp/credentials.json': {'scopes': ['gmail.modify']},
            '.config/google-drive-mcp/tokens.json': {
                'version': 2, 'accounts': {'test': {'scope': ' '.join([
                    'https://www.googleapis.com/auth/drive',
                    'https://www.googleapis.com/auth/documents',
                    'https://www.googleapis.com/auth/spreadsheets',
                    'openid', 'https://www.googleapis.com/auth/userinfo.email',
                ])}},
            },
        }
        for relative, value in files.items():
            path = test_home / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(value))
        port_file = test_home / 'Library/Application Support/Google/Chrome/DevToolsActivePort'
        port_file.parent.mkdir(parents=True)
        port_file.write_text('9222\n/devtools/browser/test\n')

    def test_rejected_startup_preserves_active_model(self) -> None:
        self.prepare_bureaucrat()
        self.environment.update(TEST_LOCAL_ALLOWED='1', TEST_MODEL_STATUS='busy', TEST_MODEL_CONTEXT='4096')
        loaded = Path(self.environment['TEST_LOCAL_LOADED'])
        for command in ['launch-coder.command', 'launch-bureaucrat.command']:
            with self.subTest(command=command):
                loaded.write_text('loaded')
                self.calls.unlink(missing_ok=True)
                result = self.invoke("--backend", "local", str(self.target), command=command)
                self.assertEqual(result.returncode, 6, result.stderr)
                self.assertIn('active with the wrong load configuration', result.stderr)
                self.assertTrue(loaded.exists())
                self.assertFalse(self.record_path.exists())
                self.assertFalse(any(call['arguments'][0] in ['load', 'unload']
                                     for call in self.calls_for('lms')))
                self.assertFalse((self.directory / 'opencode-qwen3.8-27b.lock').exists())

    def test_session_detection_with_current_opencode_commands(self) -> None:
        self.environment['TEST_LOCAL_ALLOWED'] = '1'
        for process, expected_code in [
            ('opencode --standalone /tmp/project', 7),
            ('opencode run --standalone --format json prompt', 7),
            ('opencode --model lmstudio/qwen3.8-27b#medium /tmp/project', 7),
            ('opencode --model other/model /tmp/project', 0),
        ]:
            with self.subTest(process=process):
                self.environment['TEST_PROCESS_COMMAND'] = process
                self.calls.unlink(missing_ok=True)
                self.record_path.unlink(missing_ok=True)
                result = self.invoke("--backend", "local", str(self.target))
                self.assertEqual(result.returncode, expected_code, result.stderr)
                self.assertNotIn('unbound variable', result.stderr)
                if expected_code == 7:
                    self.assertIn('4321', result.stderr)
                    self.assertEqual(self.calls_for('lms'), [])
                    self.assertFalse(self.record_path.exists())
                self.assertFalse((self.directory / 'opencode-qwen3.8-27b.lock').exists())

    def test_local_cleanup_after_model_acquisition(self) -> None:
        self.prepare_bureaucrat()
        self.environment['TEST_LOCAL_ALLOWED'] = '1'
        loaded = Path(self.environment['TEST_LOCAL_LOADED'])
        for command in ['launch-coder.command', 'launch-bureaucrat.command']:
            for preloaded in [False, True]:
                for client_exit in [0, 23]:
                    with self.subTest(command=command, preloaded=preloaded, client_exit=client_exit):
                        self.environment['TEST_OPENCODE_EXIT'] = str(client_exit)
                        if preloaded:
                            loaded.write_text('loaded')
                        self.calls.unlink(missing_ok=True)
                        result = self.invoke("--backend", "local", str(self.target), command=command)
                        self.assertEqual(result.returncode, client_exit, result.stderr)
                        operations = [call['arguments'][0] for call in self.calls_for('lms')]
                        self.assertEqual(operations.count('load'), 0 if preloaded else 1)
                        self.assertEqual(operations.count('unload'), 1)
                        self.assertFalse(loaded.exists())
                        self.assertFalse((self.directory / 'opencode-qwen3.8-27b.lock').exists())

    def test_current_opencode_version_launches(self) -> None:
        self.environment["TEST_LOCAL_ALLOWED"] = "1"
        self.environment["TEST_OPENCODE_VERSION"] = "opencode v2.5.1"
        result = self.invoke("--backend", "local", str(self.target))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.record()["cwd"], str(self.target.resolve()))

    def test_outdated_or_invalid_opencode_stops_before_model_load(self) -> None:
        self.environment["TEST_LOCAL_ALLOWED"] = "1"
        for version in ["opencode v2.5.0", "1.18.17", "", "unknown"]:
            with self.subTest(version=version):
                self.environment["TEST_OPENCODE_VERSION"] = version
                result = self.invoke("--backend", "local", str(self.target))
                self.assertEqual(result.returncode, 3, result.stderr)
                self.assertFalse(self.record_path.exists())
                self.assertEqual(self.calls_for("lms"), [])

    def test_bad_backend_is_rejected_without_local_probe(self) -> None:
        result = self.invoke("--backend", "invalid", str(self.target))
        self.assertEqual(result.returncode, 2)
        self.assertIn("backend", result.stderr.lower())
        self.assert_no_local_calls()

    def test_help_does_not_probe_memory(self) -> None:
        result = self.invoke("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--backend", result.stdout)
        self.assert_no_local_calls()

    def test_empty_backend_value_fails_early(self) -> None:
        result = self.invoke("--backend=")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assert_no_local_calls()

    def test_missing_backend_argument_fails_early(self) -> None:
        result = self.invoke("--backend")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assert_no_local_calls()

if __name__ == "__main__":
    unittest.main(verbosity=2)
