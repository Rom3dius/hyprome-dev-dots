#!/usr/bin/python3
"""Verify live daemon output using a virtual mic and a wtype recorder.

Usage: daemon_smoke.py /path/to/patched/voxtype /path/to/16khz-mono-jfk.wav [voxtype-key]
No keys are sent to the desktop and the default microphone is not changed.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


def run(args, **kwargs):
    result = subprocess.run(args, text=True, capture_output=True, **kwargs)
    if result.returncode:
        details = result.stdout + result.stderr
        if env := kwargs.get('env'):
            log = Path(env['XDG_RUNTIME_DIR']).parent / 'daemon.log'
            if log.exists():
                details += '\n' + '\n'.join(log.read_text().splitlines()[-100:])
        raise AssertionError(f'{args}: exit {result.returncode}\n{details}')
    return result.stdout.strip()


def main():
    binary, wav = map(lambda p: str(Path(p).resolve()), sys.argv[1:3])
    helper = str(Path(sys.argv[3]).resolve()) if len(sys.argv) > 3 else None
    if helper:
        assert Path(binary) == (Path.home() / '.local/bin/voxtype').resolve(), (
            'Shortcut helper tests require the installed Voxtype binary')
    if os.environ.get('VOXTYPE_TEST_REAL_WTYPE'):
        display = Path(os.environ.get('WAYLAND_DISPLAY', ''))
        assert display.is_absolute() and display.is_socket() and (
            display.resolve().parent != Path(os.environ['XDG_RUNTIME_DIR']).resolve()
        ), 'Forwarded keyboard output requires an absolute, isolated Wayland socket'
    name = f'voxtype_stream_test_{os.getpid()}'
    module = run(['pactl', 'load-module', 'module-null-sink', f'sink_name={name}'])
    daemon = None
    try:
        with tempfile.TemporaryDirectory(prefix='voxtype-live-test-') as temporary:
            root = Path(temporary)
            runtime = root / 'runtime'
            runtime.mkdir(mode=0o700)
            fakebin = root / 'bin'
            fakebin.mkdir()
            output = root / 'typed.jsonl'
            fake = fakebin / 'wtype'
            fake.write_text('#!/usr/bin/python3\nimport json,os,sys,time\n'
                            'with open(os.environ["VOXTYPE_TEST_OUTPUT"],"a") as f:\n'
                            ' f.write(json.dumps({"time":time.monotonic(),"args":sys.argv[1:]})+"\\n")\n'
                            'if real := os.environ.get("VOXTYPE_TEST_REAL_WTYPE"):\n'
                            ' import subprocess\n'
                            ' subprocess.run([real,*sys.argv[1:]],check=True)\n')
            fake.chmod(0o755)
            alsa = root / 'alsa.conf'
            alsa.write_text('pcm.!default { type pipewire capture_node "' + name + '" }\n')
            config = root / 'config.toml'
            config.write_text('''state_file = "auto"
[hotkey]
enabled = false
mode = "toggle"
[audio]
device = "default"
[audio.feedback]
enabled = false
[whisper]
mode = "remote"
remote_endpoint = "http://127.0.0.1:1337"
remote_model = "whisper-v3:turbo"
remote_timeout_secs = 180
on_demand_loading = false
streaming = true
[streaming]
interval_secs = 0.35
min_audio_secs = 0.3
max_buffer_secs = 16.0
revision_mode = true
[streaming_recovery]
enabled = true
stop_timeout_secs = 120
[output]
mode = "type"
auto_submit = false
pre_type_delay_ms = 0
[tray]
enabled = false
[osd]
enabled = false
''')
            env = os.environ | {
                'XDG_RUNTIME_DIR': str(runtime),
                'XDG_STATE_HOME': str(root / 'state'),
                'XDG_DATA_HOME': str(root / 'data'),
                'PIPEWIRE_RUNTIME_DIR': os.environ['XDG_RUNTIME_DIR'],
                'PIPEWIRE_NODE': name,
                'PIPEWIRE_ALSA': f'stream.capture.sink=true node.dont-reconnect=true node.name={name}_capture',
                'ALSA_CONFIG_PATH': str(alsa),
                'VOXTYPE_TEST_OUTPUT': str(output),
                'PATH': str(fakebin) + ':' + os.environ['PATH'],
            }
            with (root / 'daemon.log').open('w') as log:
                daemon = subprocess.Popen([binary, '-c', str(config), '--tray=false', '-v', 'daemon'],
                                          env=env, stdout=log, stderr=subprocess.STDOUT)
                def wait_state(expected, timeout=30):
                    deadline = time.monotonic() + timeout
                    while time.monotonic() < deadline:
                        if daemon.poll() is not None:
                            raise AssertionError((root / 'daemon.log').read_text())
                        state = run([binary, 'status'], env=env)
                        if state == expected:
                            return
                        time.sleep(0.1)
                    raise AssertionError(f'expected {expected}; log:\n' + (root / 'daemon.log').read_text())
                wait_state('idle')
                if helper:
                    run([helper, 'toggle'], env=env)
                else:
                    run([binary, 'record', 'start', '--no-auto-submit'], env=env)
                wait_state('streaming')
                def verify_capture():
                    graph = json.loads(run(['pw-dump']))
                    nodes = {item['info'].get('props', {}).get('node.name'): item['id']
                             for item in graph if item['type'] == 'PipeWire:Interface:Node'}
                    capture = nodes[name + '_capture']
                    links = [item['info']['props'] for item in graph
                             if item['type'] == 'PipeWire:Interface:Link'
                             and item['info']['props'].get('link.input.node') == capture]
                    assert links and all(link['link.output.node'] == nodes[name] for link in links), (
                        'test capture must be linked exclusively to the virtual sink monitor')
                verify_capture()
                started = time.monotonic()
                run(['pw-play', '--target', name, wav])
                before_stop = time.monotonic()
                events = [json.loads(line) for line in output.read_text().splitlines()] if output.exists() else []
                assert any('--' in event['args'] for event in events), (
                    'No live typing before stop:\n' + (root / 'daemon.log').read_text())
                assert run([binary, 'status'], env=env) == 'streaming'
                stop_requested = time.monotonic()
                if helper:
                    run([helper, 'toggle'], env=env)
                else:
                    run([binary, 'record', 'stop'], env=env)
                stop_command_secs = time.monotonic() - stop_requested
                deadline = time.monotonic() + 5
                while True:
                    graph = json.loads(run(['pw-dump']))
                    connected = any(item['type'] == 'PipeWire:Interface:Node' and
                                    item['info'].get('props', {}).get('node.name') == name + '_capture'
                                    for item in graph)
                    if not connected:
                        break
                    assert time.monotonic() < deadline, 'microphone capture did not stop promptly'
                    time.sleep(0.02)
                microphone_stop_secs = time.monotonic() - stop_requested
                wait_state('idle', timeout=190)
                finalize_secs = time.monotonic() - stop_requested
                events = [json.loads(line) for line in output.read_text().splitlines()]
                text = 'PREEXISTING: '
                for event in events:
                    args = event['args']
                    for index, arg in enumerate(args):
                        if arg == '-k' and args[index + 1] == 'BackSpace':
                            text = text[:-1]
                    if '--' in args:
                        text += args[args.index('--') + 1]
                    assert text.startswith('PREEXISTING: '), text
                assert 'fellow Americans' in text, text
                assert 'do for your country' in text, text
                assert not any('Return' in event['args'] for event in events), events
                first = next(event['time'] - started for event in events if '--' in event['args'])
                live = sum(event['time'] < before_stop for event in events)
                print(f'PASS: first typing at {first:.2f}s; {live} output calls before stop; {text}')
                print('TIMING: ' + json.dumps({'first_update_secs': first,
                      'stop_command_secs': stop_command_secs,
                      'microphone_stop_secs': microphone_stop_secs,
                      'stop_to_final_secs': finalize_secs}))
                output.unlink()
                transcript = root / 'hold.txt'
                run([binary, 'record', 'start', f'--file={transcript}', '--no-auto-submit'], env=env)
                wait_state('streaming')
                verify_capture()
                run(['pw-play', '--target', name, wav])
                assert not output.exists(), 'hold recording typed while the keys would be down'
                result = json.loads(run([binary, 'record', 'stop', '--wait', '--json',
                                         '--timeout', '190', '--wait-file', str(transcript)], env=env))
                assert result['status'] == 'ok', result
                assert 'do for your country' in result['text'], result
                assert not output.exists(), 'file output leaked typing'
                print('PASS: hold-mode streaming remained silent and returned a complete final transcript')
    finally:
        if daemon is not None:
            daemon.terminate()
            try:
                daemon.wait(timeout=5)
            except subprocess.TimeoutExpired:
                daemon.kill()
                daemon.wait()
        run(['pactl', 'unload-module', module])


if __name__ == '__main__':
    main()
