"""Start the same-node vLLM server and generate a private Pi directory for this run."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

from jinja2 import Template, StrictUndefined


def write_profile(directory, template, info):
    context = int(info['contextWindow'])
    port = int(info['port'])
    if not (context > 1 and 0 < port < 65536 and info['modelid']):
        raise ValueError('Invalid server_info.json model metadata')
    rendered = Template(template.read_text(), undefined=StrictUndefined).render(
        **{**info, 'hostname': '127.0.0.1'})
    models = json.loads(rendered)
    model = models['providers']['vllm']['models'][0]
    model['maxTokens'] = min(model['maxTokens'], max(1, context // 4))
    settings = {'defaultProvider': 'vllm', 'defaultModel': info['modelid'],
                'compaction': {'reserveTokens': model['maxTokens'],
                               'keepRecentTokens': min(8192, max(1, context // 4))}}
    directory.mkdir(mode=0o700)
    for name, data in [('models', models), ('settings', settings)]:
        (directory / f'{name}.json').write_text(json.dumps(data, indent=2) + '\n')


@contextmanager
def local_profile(repo, run, preset, timeout=1800):
    run = Path(run).resolve()
    run.mkdir(exist_ok=True, parents=True)
    profile = run / 'pi_dir'
    state = run / 'vllm_state'
    if profile.exists():
        raise FileExistsError(f'Use a fresh run directory: {profile} already exists')
    state.mkdir()  # refuse to consume stale readiness metadata
    info_path = state / 'server_info.json'
    log = state / 'launcher.log'
    env = os.environ.copy()
    env['HOSTNAME'] = socket.gethostname()
    env['PYTHONPATH'] = os.pathsep.join(filter(None, [str(repo), str(repo / 'paper_repli'), env.get('PYTHONPATH')]))
    cmd = [sys.executable, '-m', 'llm_local.serve_vllm', f'vllm={preset}',
           f'hydra.run.dir={state}', f'vllm.model_path={state}']
    with log.open('w') as output:
        proc = subprocess.Popen(cmd, env=env, stdout=output, stderr=subprocess.STDOUT,
                                start_new_session=True)
        try:
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    raise RuntimeError(f'vLLM exited before readiness. See {log}')
                try:
                    info = json.loads(info_path.read_text())
                except (FileNotFoundError, json.JSONDecodeError):
                    info = {}  # server writes JSON in place
                if info.get('server_ready') is True:
                    break
                time.sleep(1)
            else:
                raise TimeoutError(f'vLLM did not become ready. See {log}')
            write_profile(profile, repo / 'paper_repli/llm_local/templates/models.json.j2', info)
            yield profile
        finally:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            except ProcessLookupError:
                proc.wait()
