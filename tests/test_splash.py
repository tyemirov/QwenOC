from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import threading
import pytest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import test_backends

MODEL = 'incoai/Qwen3.8-27B-Splash'
QWEN4_MODEL = 'unsloth/Qwen4-35B-A3B-GGUF:UD-Q6_K'
REQUEST_LOG = 'Done · input 556 · output 110 · 13.5 tok/s'
REQUEST_ERROR = 'Splash request diagnostic on stderr'


class SplashHandler(BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        if self.path == '/ready' and getattr(self.server, 'unrelated_service', False):
            self.send_error(404)
            return
        if self.path == '/ready':
            payload = {'status': 'ready'}
        elif self.path == '/v1/models':
            payload = {'data': [{'id': self.server.model, 'context_length': self.server.context}]}
        elif self.path == '/test-request':
            print(REQUEST_LOG, flush=True)
            print(REQUEST_ERROR, file=sys.stderr, flush=True)
            payload = {'status': 'complete'}
        else:
            self.send_error(404)
            return
        if self.path != '/ready' and self.server.api_key and self.headers.get('Authorization') != 'Bearer ' + self.server.api_key:
            self.send_error(401)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.end_headers()
        self.wfile.write(json.dumps(payload).encode())


def start_server(port=0, model=MODEL, context=65536, api_key=''):
    server = ThreadingHTTPServer(('127.0.0.1', port), SplashHandler)
    server.model, server.context, server.api_key = model, context, api_key
    return server


class TestSplash:
    def setup_method(self):
        self.harness = test_backends.BackendLaunchTests()
        self.harness.setUp()
        self.harness.environment['TEST_LOCAL_ALLOWED'] = '1'
        self.harness.environment['TEST_MEMORY_GIB'] = '48'
        self.harness.environment.pop('SPLASH_API_KEY', None)
        self.server = start_server()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.harness.environment['TEST_CURL_BIN'] = shutil.which('curl')
        self.harness.environment.pop('SPLASH_PORT', None)
        self.harness.environment['TEST_SPLASH_PORT'] = str(self.server.server_port)
        with self.harness.shell_environment.open('a') as script:
            script.write('sysctl() { if [[ "$2" == machdep.cpu.brand_string ]]; then echo "${TEST_CHIP:-Apple M5 Pro}"; else echo "$((TEST_MEMORY_GIB * 1073741824))"; fi; }\nexport -f sysctl\n')
            script.write('sw_vers() { echo "${TEST_OS:-27.2.1}"; }\nexport -f sw_vers\n')
            script.write('curl() { local arg; local args=(); for arg in "$@"; do case "$arg" in http://127.0.0.1:8000/*) arg="http://127.0.0.1:$TEST_SPLASH_PORT/${arg#http://127.0.0.1:8000/}" ;; esac; args+=("$arg"); done; "$TEST_CURL_BIN" "${args[@]}"; }\nexport -f curl\n')
            script.write(f'splash() {{ exec "{sys.executable}" "{Path(__file__).resolve()}" --serve "$@"; }}\nexport -f splash\n')
            script.write('node() { if [[ "$1" == */scripts/check-mcp.mjs ]]; then echo "$3 $4" > "$TMPDIR/mcp-check"; return "${TEST_MCP_EXIT:-0}"; fi; command node "$@"; }\nexport -f node\n')
        self.harness.environment['TEST_SPLASH_LIFECYCLE'] = str(self.harness.directory / 'lifecycle')

    @pytest.mark.parametrize('memory,model', [(48, MODEL), (64, QWEN4_MODEL)])
    @pytest.mark.parametrize('invocation', ['--standalone /tmp/project', '--model {model} /tmp/project',
                                            '--model {model}#low /tmp/project'])
    def test_existing_session_blocks_splash_startup(self, memory: int, model: str, invocation: str) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = str(memory)
        self.harness.environment['TEST_PROCESS_COMMAND'] = 'opencode ' + invocation.format(model='splash/' + model)
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 7, result.stderr
        assert 'already has an OpenCode session' in result.stderr
        assert 'unbound variable' not in result.stderr
        assert not self.harness.record_path.exists()
        assert not Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).exists()
        assert not (self.harness.directory / 'opencode-qwen3.8-27b.lock').exists()

    @pytest.mark.parametrize('memory', [64, 96])
    @pytest.mark.parametrize('command', ['launch-coder.command', 'launch-opencode.command', 'install.command', 'doctor.command'])
    def test_qwen4_selected_on_large_hosts(self, memory: int, command: str) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = str(memory)
        self.server.model = QWEN4_MODEL
        arguments = [] if command == 'install.command' else [str(self.harness.target)]
        result = self.harness.invoke(*arguments, command=command)
        assert result.returncode == 0, result.stderr
        config = self.harness.record()['config']
        assert config['model'] == 'splash/' + QWEN4_MODEL
        model = config['providers']['splash']['models'][QWEN4_MODEL]
        assert 'UD-Q6_K' in model['name']
        assert model['body']['reasoning_effort'] == 'high'
        assert [v['id'] for v in model['variants']] == ['none', 'low', 'high', 'xhigh']
        if 'qwen-local' in config['agents']:
            assert config['agents']['qwen-local']['model'] == config['model'] + '#xhigh'
        assert model['limit']['context'] == self.server.context
        assert all(agent['model'].startswith('splash/' + QWEN4_MODEL + '#') for agent in config['agents'].values())

    @pytest.mark.parametrize('chip,os_version', [('Apple M2 Max', '27.2'), ('Apple M3 Max', '26.3')])
    def test_default_on_mac_without_splash_support(self, chip, os_version):
        self.harness.environment.update(TEST_MEMORY_GIB='64', TEST_CHIP=chip, TEST_OS=os_version)
        with self.harness.shell_environment.open('a') as script:
            script.write('curl() { "' + sys.executable + '" "$TEST_HELPER" curl "$@"; }\nexport -f curl\n')
        result = self.harness.invoke(str(self.harness.target))
        assert result.returncode == 0, result.stderr
        assert self.harness.record()['config']['model'] == test_backends.LOCAL_MODEL

    def test_qwen4_caps_context_for_existing_server(self):
        self.harness.environment['TEST_MEMORY_GIB'] = '64'
        self.server.model = QWEN4_MODEL
        self.server.context = 1048576
        result = self.harness.invoke(str(self.harness.target))
        assert result.returncode == 0, result.stderr
        config = self.harness.record()['config']
        assert config['providers']['splash']['models'][QWEN4_MODEL]['limit'] == {
            'context': 131072, 'input': 98304, 'output': 32768}
        assert config['compaction']['buffer'] == 32768

    @pytest.mark.parametrize('other_model', [MODEL, 'unsloth/Qwen4-35B-A3B-GGUF:UD-Q4_K_M'])
    def test_qwen4_rejects_existing_four_bit_server(self, other_model: str) -> None:
        self.server.model = other_model
        self.harness.environment['TEST_MEMORY_GIB'] = '64'
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 5, result.stderr
        assert QWEN4_MODEL in result.stderr
        assert not self.harness.record_path.exists()

    def test_qwen4_owned_server_uses_exact_variant(self) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = '64'
        self.test_owned_server_stops_and_preserves_client_exit()
        assert self.harness.record()['config']['model'] == 'splash/' + QWEN4_MODEL

    def test_qwen4_bureaucrat_preserves_workspace_tools(self) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = '64'
        self.server.model = QWEN4_MODEL
        self.test_bureaucrat_preserves_workspace_tools(expected_model=QWEN4_MODEL)

    @pytest.mark.parametrize('memory', [36, 63])
    def test_four_bit_below_qwen4_threshold(self, memory: int) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = str(memory)
        self.test_launcher_uses_splash_context_and_reasoning()

    def test_unsupported_memory_stops_before_server_start(self) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = '32'
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 2, result.stderr
        assert 'No Splash model profile for 32 GiB' in result.stderr
        assert not self.harness.record_path.exists()

    def test_qwen4_requires_gguf_capable_cli(self) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = '64'
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write('splash() { printf "Splash package only\\n"; }\nexport -f splash\n')
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 3, result.stderr
        assert 'GGUF' in result.stderr
        assert not Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).exists()

    def test_qwen4_rejects_old_gguf_cli(self):
        self.harness.environment['TEST_MEMORY_GIB'] = '64'
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write('splash() { if [[ "$1" == --version ]]; then echo "Splash 1.7.4"; else echo GGUF; fi; }\nexport -f splash\n')
        result = self.harness.invoke(command='doctor.command')
        assert result.returncode == 1
        assert '1.8.1' in result.stderr

    def test_qwen4_offline_doctor_checks_cli_capability(self) -> None:
        self.harness.environment['TEST_MEMORY_GIB'] = '64'
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write('splash() { printf "Splash package only\\n"; }\nexport -f splash\n')
        result = self.harness.invoke('--backend=splash', command='doctor.command')
        assert result.returncode == 1, result.stderr
        assert 'GGUF' in result.stderr

    def teardown_method(self):
        self.server.shutdown()
        self.server.server_close()
        self.harness.doCleanups()

    def test_launcher_uses_splash_context_and_reasoning(self):
        result = self.harness.invoke('--backend', 'splash', str(self.harness.target))
        assert result.returncode == 0, result.stderr
        record = self.harness.record()
        config = record['config']
        assert config['model'] == 'splash/' + MODEL
        assert config['policies'][-1] == {'action': 'provider.use', 'resource': 'splash', 'effect': 'allow'}
        assert list(config['providers']) == ['splash']
        provider = config['providers']['splash']
        assert provider['settings']['baseURL'] == 'http://127.0.0.1:8000/v1'
        model = provider['models'][MODEL]
        assert model['limit'] == {'context': 65536, 'input': 49152, 'output': 16384}
        assert next(v for v in model['variants'] if v['id'] == 'xhigh') == {'id': 'xhigh', 'body': {'reasoning_effort': 'xhigh'}}
        assert model['body'] == {'reasoning_effort': 'medium', 'temperature': 1.0, 'top_p': 0.95, 'top_k': 20}
        assert config['agents']['qwen-local']['model'] == 'splash/' + MODEL + '#medium'
        assert config['compaction']['buffer'] == 16384
        assert record['arguments'][0] == '--standalone'
        assert Path(record['arguments'][1]).resolve() == self.harness.target.resolve()
        assert not self.harness.calls_for('lms')
        assert not Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).exists()

    def test_wrong_model_is_rejected(self):
        self.server.model = 'incoai/Qwen3.6-35B-A3B-Splash'
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode != 0
        assert MODEL in result.stderr
        assert not self.harness.record_path.exists()

    def test_invalid_context_is_rejected(self):
        self.server.context = '65536'
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode != 0
        assert not self.harness.record_path.exists()

    def test_api_key_authentication(self):
        self.server.api_key = 'splash-test-key'
        self.harness.environment['SPLASH_API_KEY'] = self.server.api_key
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 0, result.stderr
        assert 'splash-test-key' not in result.stdout + result.stderr
        assert self.harness.record()['config']['providers']['splash']['settings']['apiKey'] == '{env:SPLASH_API_KEY}'

    def test_wrong_api_key_does_not_start_another_server(self):
        self.server.api_key = 'required-key'
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode != 0
        assert not Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).exists()

    def test_doctor_uses_live_splash_without_lm_studio(self):
        result = self.harness.invoke('--backend=splash', '--require-live', str(self.harness.target), command='doctor.command')
        assert result.returncode == 0, result.stderr
        assert 'Splash' in result.stdout
        assert not self.harness.calls_for('lms')
        assert (self.harness.directory / 'mcp-check').read_text().strip() == 'context7 gh_grep'

    def test_live_doctor_reports_mcp_failure(self):
        self.harness.environment['TEST_MCP_EXIT'] = '1'
        result = self.harness.invoke('--backend=splash', '--require-live', command='doctor.command')
        assert result.returncode == 1
        assert 'coder MCP' in result.stdout + result.stderr

    def test_doctor_offline_is_read_only(self):
        self.server.shutdown()
        self.server.server_close()
        result = self.harness.invoke('--backend=splash', command='doctor.command')
        assert result.returncode == 0, result.stderr
        assert 'live checks skipped' in result.stdout
        assert not (self.harness.directory / 'mcp-check').exists()
        assert not Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).exists()
        result = self.harness.invoke('--backend=splash', '--require-live', command='doctor.command')
        assert result.returncode != 0
        assert not Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).exists()

    def test_launchers_only_is_repeatable_and_preserves_opencode(self):
        bin_dir = Path(self.harness.environment['HOME']) / '.local/bin'
        bin_dir.mkdir(parents=True)
        (bin_dir / 'opencode').write_text('original')
        for _ in range(2):
            result = self.harness.invoke('--launchers-only', command='install.command')
            assert result.returncode == 0, result.stderr
        assert not self.harness.calls_for('opencode')
        assert not self.harness.calls_for('lms')
        assert not self.harness.calls_for('brew')
        assert (bin_dir / 'opencode').read_text() == 'original'
        for name in ['qwen-coder', 'qwen-oc']:
            result = self.harness.invoke('--backend=splash', '--', '--theme', 'my theme', command=str(bin_dir / name))
            assert result.returncode == 0, result.stderr
            assert Path(self.harness.record()['cwd']) == self.harness.directory.resolve()
            assert self.harness.record()['arguments'][-2:] == ['--theme', 'my theme']
        result = self.harness.invoke('--help', command=str(bin_dir / 'qwen-bureaucrat'))
        assert result.returncode == 0, result.stderr
        assert '--reauthorize' in result.stdout

    @pytest.mark.parametrize('kind', ['file', 'link'])
    def test_launcher_conflicts_preserve_existing_commands(self, kind):
        bin_dir = Path(self.harness.environment['HOME']) / '.local/bin'
        bin_dir.mkdir(parents=True)
        existing = bin_dir / 'qwen-bureaucrat'
        if kind == 'link':
            existing.symlink_to('another-tool')
        else:
            existing.write_text('original')
        result = self.harness.invoke('--launchers-only', command='install.command')
        assert result.returncode != 0
        assert str(existing) in result.stderr
        assert list(bin_dir.iterdir()) == [existing]
        if kind == 'link':
            assert os.readlink(existing) == 'another-tool'
        else:
            assert existing.read_text() == 'original'

    def test_installer_and_alias_use_splash(self):
        result = self.harness.invoke('--backend=splash', command='install.command')
        assert result.returncode == 0, result.stderr
        assert not self.harness.calls_for('lms')
        assert (Path(self.harness.environment['HOME']) / '.local/bin/qwen-coder').is_symlink()
        result = self.harness.invoke('--backend=splash', str(self.harness.target), command='launch-opencode.command')
        assert result.returncode == 0, result.stderr
        assert self.harness.record()['config']['model'] == 'splash/' + MODEL

    def test_owned_server_startup_failure_is_reported(self):
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write('splash() { printf "resource_assembly: insufficient memory\\n" >&2; return 9; }\nexport -f splash\n')
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 5, result.stderr
        assert 'stopped before readiness' in result.stderr
        assert 'resource_assembly: insufficient memory' in result.stderr
        logs = list((Path(self.harness.environment['HOME']) / 'Library/Logs/QwenOC').glob('splash.*'))
        assert len(logs) == 1
        assert 'resource_assembly: insufficient memory' in logs[0].read_text()
        assert not self.harness.record_path.exists()
        assert not (self.harness.directory / 'opencode-qwen3.8-27b.lock').exists()

    def test_owned_server_logs_do_not_reach_opencode_terminal(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write(f'opencode() {{ if [[ "$1" != "--version" ]]; then curl -fsS http://127.0.0.1:8000/test-request >/dev/null || return; fi; "{sys.executable}" "$TEST_HELPER" opencode "$@"; }}\nexport -f opencode\n')
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 0, result.stderr
        assert self.harness.record_path.exists()
        assert REQUEST_LOG not in result.stdout + result.stderr
        assert REQUEST_ERROR not in result.stdout + result.stderr
        logs = list((Path(self.harness.environment['HOME']) / 'Library/Logs/QwenOC').glob('splash.*'))
        assert len(logs) == 1
        assert str(logs[0]) in result.stdout
        assert REQUEST_LOG in logs[0].read_text()
        assert REQUEST_ERROR in logs[0].read_text()

    def test_model_override_is_rejected(self):
        result = self.harness.invoke('--backend=splash', str(self.harness.target), '--', '--model', 'another/model')
        assert result.returncode == 2, result.stderr
        assert not self.harness.record_path.exists()

    def test_local_session_lock_is_respected(self):
        lock = self.harness.directory / 'opencode-qwen3.8-27b.lock'
        lock.mkdir()
        (lock / 'pid').write_text(str(os.getpid()))
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 7, result.stderr
        assert (lock / 'pid').read_text() == str(os.getpid())
        assert not self.harness.record_path.exists()

    def test_bureaucrat_preserves_workspace_tools(self, expected_model=MODEL):
        home = Path(self.harness.environment['HOME'])
        gmail = home / '.gmail-mcp'
        drive = home / '.config/google-drive-mcp'
        gmail.mkdir(parents=True)
        drive.mkdir(parents=True)
        (gmail / 'gcp-oauth.keys.json').write_text('{"installed": {}}')
        (gmail / 'credentials.json').write_text('{"scopes": ["gmail.modify"]}')
        scopes = ['openid', 'https://www.googleapis.com/auth/userinfo.email']
        scopes += ['https://www.googleapis.com/auth/' + scope for scope in ['drive', 'documents', 'spreadsheets']]
        (drive / 'tokens.json').write_text(json.dumps({'version': 2, 'accounts': {'test': {'scope': ' '.join(scopes)}}}))
        chrome_app = self.harness.directory / 'Chrome.app'
        chrome_bin = chrome_app / 'Contents/MacOS/Google Chrome'
        chrome_bin.parent.mkdir(parents=True)
        chrome_bin.symlink_to('/usr/bin/true')
        chrome_data = home / 'Library/Application Support/Google/Chrome'
        chrome_data.mkdir(parents=True)
        (chrome_data / 'DevToolsActivePort').write_text('9222\n/devtools/browser/test\n')
        with self.harness.shell_environment.open('a') as script:
            script.write(f'osascript() {{ [[ "$*" == *"NSWorkspace"* ]] || return 1; printf "%s\\n" "{chrome_app}/"; }}\nexport -f osascript\n')
            script.write("awk() { if [[ \"$1\" == '{print $NF}' ]]; then printf '144.0.0\\n'; else command awk \"$@\"; fi; }\nexport -f awk\n")
            script.write('pgrep() { [[ "$*" == "-x Google Chrome" ]]; }\nexport -f pgrep\n')
            script.write('gcloud() { return 0; }\nexport -f gcloud\n')
        result = self.harness.invoke('--backend=splash', str(self.harness.target), command='launch-bureaucrat.command')
        assert result.returncode == 0, result.stderr
        config = self.harness.record()['config']
        assert config['default_agent'] == 'qwen-bureaucrat'
        assert config['agents']['qwen-bureaucrat']['model'] == 'splash/' + expected_model + ('#high' if expected_model == QWEN4_MODEL else '#low')
        assert set(config['mcp']['servers']) == {'gmail', 'google_drive', 'chrome'}
        assert not self.harness.calls_for('lms')

    def simulate_missing_splash(self) -> Path:
        installed = self.harness.directory / 'splash-installed'
        self.harness.environment['TEST_SPLASH_INSTALLED'] = str(installed)
        with self.harness.shell_environment.open('a') as script:
            script.write('command() { if [[ "$*" == "-v splash" && ! -f "$TEST_SPLASH_INSTALLED" ]]; then return 1; fi; builtin command "$@"; }\nexport -f command\n')
            script.write('brew() { printf "%s\\n" "$*" > "$TEST_SPLASH_INSTALLED"; }\nexport -f brew\n')
        return installed

    def test_coder_installs_missing_splash_then_launches(self) -> None:
        installed = self.simulate_missing_splash()
        self.test_owned_server_stops_and_preserves_client_exit()
        assert installed.read_text() == 'install incoai/tap/splash\n'

    def test_bureaucrat_installs_missing_splash_then_launches(self) -> None:
        installed = self.simulate_missing_splash()
        self.server.shutdown()
        self.server.server_close()
        self.test_bureaucrat_preserves_workspace_tools()
        assert installed.read_text() == 'install incoai/tap/splash\n'

    def test_bureaucrat_install_failure_precedes_workspace_setup(self) -> None:
        self.simulate_missing_splash()
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write('brew() { return 42; }\nexport -f brew\n')
        result = self.harness.invoke('--backend=splash', str(self.harness.target), command='launch-bureaucrat.command')
        assert result.returncode == 3, result.stderr
        assert 'Could not install Splash' in result.stderr
        assert not self.harness.record_path.exists()
        assert not (Path(self.harness.environment['HOME']) / '.gmail-mcp').exists()

    def test_missing_homebrew_reports_actionable_error(self) -> None:
        self.simulate_missing_splash()
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write('command() { case "$*" in "-v splash"|"-v brew") return 1 ;; esac; builtin command "$@"; }\nexport -f command\n')
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 3, result.stderr
        assert 'Install Homebrew' in result.stderr
        assert not self.harness.record_path.exists()

    def test_installation_must_expose_splash_command(self) -> None:
        self.simulate_missing_splash()
        self.server.shutdown()
        self.server.server_close()
        with self.harness.shell_environment.open('a') as script:
            script.write('brew() { return 0; }\nexport -f brew\n')
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 3, result.stderr
        assert 'splash is not in PATH' in result.stderr
        assert not self.harness.record_path.exists()

    def test_existing_server_needs_no_installation(self) -> None:
        installed = self.simulate_missing_splash()
        self.test_launcher_uses_splash_context_and_reasoning()
        assert not installed.exists()

    def test_doctor_does_not_install_missing_splash(self) -> None:
        installed = self.simulate_missing_splash()
        self.server.shutdown()
        self.server.server_close()
        result = self.harness.invoke('--backend=splash', command='doctor.command')
        assert result.returncode == 1, result.stderr
        assert not installed.exists()

    def test_port_override_is_rejected(self) -> None:
        self.harness.environment['SPLASH_PORT'] = '8001'
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 2, result.stderr
        assert 'Unset SPLASH_PORT' in result.stderr
        assert not self.harness.record_path.exists()

    def test_unrelated_http_service_is_not_replaced(self) -> None:
        self.server.unrelated_service = True
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 5, result.stderr
        assert 'not a ready Splash server' in result.stderr
        assert not self.harness.record_path.exists()
        assert not Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).exists()

    def test_owned_server_stops_and_preserves_client_exit(self):
        self.server.shutdown()
        self.server.server_close()
        self.harness.environment['TEST_OPENCODE_EXIT'] = '17'
        result = self.harness.invoke('--backend=splash', str(self.harness.target))
        assert result.returncode == 17, result.stderr
        assert Path(self.harness.environment['TEST_SPLASH_LIFECYCLE']).read_text() == 'started\nstopped\n'
        assert not (self.harness.directory / 'opencode-qwen3.8-27b.lock').exists()


if __name__ == '__main__' and '--serve' in sys.argv:
    import signal
    parser = argparse.ArgumentParser(prog='splash')
    parser.add_argument('--version', action='version', version='Splash 1.8.1')
    commands = parser.add_subparsers(dest='command', required=True)
    serve = commands.add_parser('serve')
    serve.add_argument('--model', required=True, help='upstream model with a GGUF variant')
    serve.add_argument('--max-context', type=int)
    serve.add_argument('--kv-format')
    args = parser.parse_args(sys.argv[2:])
    assert args.model in (MODEL, QWEN4_MODEL)
    if args.model == QWEN4_MODEL:
        assert args.max_context == 131072 and args.kv_format == 'int8'
    else:
        assert args.max_context is None and args.kv_format is None
    port = int(os.environ['TEST_SPLASH_PORT'])
    lifecycle = Path(os.environ['TEST_SPLASH_LIFECYCLE'])
    server = start_server(port, model=args.model)
    lifecycle.write_text('started\n')
    def stop(*_args):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        with lifecycle.open('a') as output:
            output.write('stopped\n')
