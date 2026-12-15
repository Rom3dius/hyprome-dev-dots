"""Regression checks for verified installs and dictation's submit policy."""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load_script(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / '.local/bin' / name))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.module = load_script('install-local-inference')
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.home = Path(self.directory.name)
        self.module.HOME = self.home
        self.payload = b'#!/bin/sh\necho test\n'
        self.checksum = hashlib.sha256(self.payload).hexdigest()
        self.module.ARTIFACTS = {'voxtype': (
            'test', 'test/repo', 'test', 'voxtype', self.checksum, {'voxtype': 'voxtype'})}

    def test_verified_install_and_repeat_preserve_original_binary(self):
        original = self.home / '.local/bin/voxtype'
        original.parent.mkdir(parents=True)
        original.write_bytes(b'original')
        with patch.object(self.module.urllib.request, 'urlopen', return_value=io.BytesIO(self.payload)) as fetch:
            self.module.install('voxtype')
            self.module.install('voxtype')
        fetch.assert_called_once()
        self.assertTrue(original.is_symlink())
        self.assertEqual(original.read_bytes(), self.payload)
        self.assertEqual(original.with_name('voxtype.pre-local-inference').read_bytes(), b'original')

    def test_corrupt_cache_is_refetched(self):
        cache = self.home / '.cache/local-inference' / self.checksum
        cache.parent.mkdir(parents=True)
        cache.write_bytes(b'corrupt')
        with patch.object(self.module.urllib.request, 'urlopen', return_value=io.BytesIO(self.payload)) as fetch:
            self.module.install('voxtype')
        fetch.assert_called_once()
        self.assertEqual(cache.read_bytes(), self.payload)

    def test_checksum_failure_does_not_activate_download(self):
        with patch.object(self.module.urllib.request, 'urlopen', return_value=io.BytesIO(b'tampered')):
            with self.assertRaisesRegex(RuntimeError, 'SHA256 mismatch'):
                self.module.install('voxtype')
        self.assertFalse((self.home / '.local/bin/voxtype').exists())
        self.assertFalse((self.home / '.local/share/voxtype/test').exists())

    def test_nested_archive_installs_binary_with_sibling_libraries(self):
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode='w:gz') as archive:
            for name, content in [('release/server', b'binary'), ('release/libllama.so', b'library')]:
                info = tarfile.TarInfo(name)
                info.size = len(content)
                info.mode = 0o755
                archive.addfile(info, io.BytesIO(content))
        archive_bytes = payload.getvalue()
        checksum = hashlib.sha256(archive_bytes).hexdigest()
        self.module.ARTIFACTS = {'llama.cpp': (
            'test', 'test/repo', 'test', 'release.tar.gz', checksum, {'llama-server': 'release/server'})}
        with patch.object(self.module.urllib.request, 'urlopen', return_value=io.BytesIO(archive_bytes)):
            self.module.install('llama.cpp')
        target = (self.home / '.local/bin/llama-server').resolve()
        self.assertEqual(target.read_bytes(), b'binary')
        self.assertEqual((target.parent / 'libllama.so').read_bytes(), b'library')


class DictationSubmitTests(unittest.TestCase):
    def setUp(self):
        self.module = load_script('voxtype-key')
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.module.RUNTIME = Path(self.directory.name)
        # Tests must never invoke desktop typing or the real microphone.
        self.module.VOXTYPE = str(self.module.RUNTIME / 'fake-voxtype')
        self.module.WTYPE = str(self.module.RUNTIME / 'fake-wtype')
        self.transcript = self.module.RUNTIME / 'transcript.txt'
        self.transcript.write_text('stale text')
        self.module.save_state({'mode': 'hold', 'transcript': str(self.transcript)})

    def test_success_types_then_submits_once(self):
        with patch.object(self.module, 'command', return_value=json.dumps({'status': 'ok', 'text': 'hello'})), \
                patch.object(self.module.time, 'sleep'), \
                patch.object(self.module, 'emit', return_value=True) as emit, \
                patch.object(self.module.subprocess, 'run') as run:
            self.module.release()
        self.assertEqual([call.args[1:] for call in emit.call_args_list], [
            ('--', 'hello'), ('-k', 'Return')])
        run.assert_not_called()
        self.assertFalse(self.transcript.exists())

    def test_empty_and_failed_outcomes_never_type_or_submit(self):
        for outcome in [{'status': 'ok', 'text': '  '}, {'status': 'failed', 'text': 'stale text'}]:
            with self.subTest(outcome=outcome):
                self.transcript.write_text('stale text')
                self.module.save_state({'mode': 'hold', 'transcript': str(self.transcript)})
                with patch.object(self.module, 'command', return_value=json.dumps(outcome)), \
                        patch.object(self.module.subprocess, 'run') as run:
                    self.module.release()
                run.assert_not_called()
                self.assertFalse(self.transcript.exists())

    def test_failed_stop_never_submits_stale_file(self):
        with patch.object(self.module, 'command', side_effect=subprocess.CalledProcessError(1, 'voxtype')), \
                patch.object(self.module.subprocess, 'run') as run:
            with self.assertRaises(subprocess.CalledProcessError):
                self.module.release()
        run.assert_not_called()
        self.assertFalse(self.transcript.exists())
        self.assertEqual(self.module.read_state(), {})

    def test_stopping_toggle_session_never_submits(self):
        with patch.object(self.module, 'command', side_effect=['recording', '']) as command, \
                patch.object(self.module.subprocess, 'run') as run:
            self.module.press()
            self.module.release()
        self.assertEqual(command.call_args_list[-1].args, ('record', 'stop'))
        run.assert_not_called()
        self.assertEqual(self.module.read_state()['mode'], 'finishing')

    def test_toggle_starts_live_immediately_without_a_release_event(self):
        self.module.save_state({'mode': 'finishing', 'token': 'old'})
        with patch.object(self.module, 'command', side_effect=['idle', '']) as command, \
                patch.object(self.module.time, 'sleep') as sleep, \
                patch.object(self.module, 'emit') as emit:
            self.module.press(toggle=True)
        self.assertEqual([call.args for call in command.call_args_list], [
            ('status',), ('record', 'start', '--no-auto-submit')])
        self.assertEqual(self.module.read_state()['mode'], 'toggle')
        sleep.assert_not_called()
        emit.assert_not_called()

    def test_toggle_stops_without_needing_a_release_event(self):
        self.module.save_state({'mode': 'toggle', 'token': 'active'})
        with patch.object(self.module, 'command', side_effect=['streaming', '']) as command, \
                patch.object(self.module, 'emit') as emit:
            self.module.press(toggle=True)
        self.assertEqual([call.args for call in command.call_args_list], [
            ('status',), ('record', 'stop')])
        self.assertEqual(self.module.read_state()['mode'], 'finishing')
        emit.assert_not_called()

    def test_short_cli_commands_have_a_timeout(self):
        with patch.object(self.module.subprocess, 'run') as run:
            self.module.command('status')
        self.assertEqual(run.call_args.kwargs['timeout'], self.module.COMMAND_TIMEOUT)

    def test_second_stop_recovers_instead_of_repeating_stop(self):
        previous = {'mode': 'finishing', 'token': 'old'}
        self.module.save_state(previous)
        with patch.object(self.module, 'command', return_value='streaming') as command, \
                patch.object(self.module, 'recover') as recover:
            self.module.press()
            self.module.release()
        command.assert_called_once_with('status')
        self.assertEqual(recover.call_args.args[0], previous)
        self.assertEqual(self.module.read_state()['mode'], 'recovering')

    def test_new_press_is_not_blocked_by_hold_wait_and_old_result_cannot_submit(self):
        waiting = threading.Event()
        finish = threading.Event()
        failures = []

        def command(*args, **kwargs):
            if args == ('status',):
                return 'streaming'
            waiting.set()
            if not finish.wait(3):
                raise AssertionError('shortcut was blocked by the hold waiter')
            return json.dumps({'status': 'ok', 'text': 'late transcript'})

        def release():
            try:
                self.module.release()
            except Exception as error:
                failures.append(error)

        with patch.object(self.module, 'command', side_effect=command), \
                patch.object(self.module, 'recover') as recover, \
                patch.object(self.module.subprocess, 'Popen') as output:
            worker = threading.Thread(target=release)
            worker.start()
            try:
                self.assertTrue(waiting.wait(1))
                started = time.monotonic()
                self.module.press()
                self.assertLess(time.monotonic() - started, 0.5)
                recover.assert_called_once()
            finally:
                finish.set()
                worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(failures, [])
            output.assert_not_called()
        self.assertEqual(self.module.read_state()['mode'], 'recovering')

    def test_cancel_stops_only_the_registered_child_and_keeps_new_state(self):
        self.module.save_state({'mode': 'finishing', 'token': 'old'})
        results = []
        worker = threading.Thread(target=lambda: results.append(self.module.run_current(
            'old', [sys.executable, '-c', 'import time; time.sleep(60)'], 5)))
        worker.start()
        previous = None
        try:
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                with self.module.locked():
                    state = self.module.read_state()
                    if state.get('child_pid'):
                        previous = state
                        self.module.save_state({'mode': 'pending', 'token': 'new'})
                        break
                time.sleep(0.01)
            self.assertIsNotNone(previous)
            self.module.stop_child(previous)
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(results, [None])
            self.assertEqual(self.module.read_state(), {'mode': 'pending', 'token': 'new'})
        finally:
            if previous:
                self.module.stop_child(previous)
            worker.join(6)

    def test_cancelled_generation_never_starts_a_typing_process(self):
        self.module.save_state({'mode': 'pending', 'token': 'new'})
        with patch.object(self.module.subprocess, 'Popen') as output:
            self.assertFalse(self.module.emit('old', '-k', 'Return'))
        output.assert_not_called()

    def test_stale_child_identity_never_signals_an_unrelated_process(self):
        process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        try:
            self.module.stop_child({'child_pid': process.pid, 'child_start': 'wrong-generation'})
            self.assertIsNone(process.poll())
        finally:
            process.terminate()
            process.wait(timeout=2)

    def test_unresponsive_status_recovers_instead_of_holding_the_shortcut(self):
        with patch.object(self.module, 'command', side_effect=subprocess.TimeoutExpired('status', 3)), \
                patch.object(self.module, 'recover') as recover:
            self.module.press()
        recover.assert_called_once()
        self.assertEqual(self.module.read_state()['mode'], 'recovering')

    def test_output_failure_never_sends_enter(self):
        with patch.object(self.module, 'command', return_value=json.dumps({'status': 'ok', 'text': 'hello'})), \
                patch.object(self.module.time, 'sleep'), \
                patch.object(self.module, 'emit', return_value=False) as emit:
            self.module.release()
        self.assertEqual([call.args[1:] for call in emit.call_args_list], [('--', 'hello')])

    def test_recovery_timeout_is_bounded_and_releases_recovery_state(self):
        self.module.save_state({'mode': 'recovering', 'token': 'reset'})
        with patch.object(self.module.subprocess, 'run', side_effect=subprocess.TimeoutExpired('systemctl', 8)) as run:
            with self.assertRaises(subprocess.TimeoutExpired):
                self.module.recover({}, 'reset')
        self.assertEqual(run.call_args.kwargs['timeout'], 8)
        self.assertEqual(self.module.read_state(), {'mode': 'ignore'})


if __name__ == '__main__':
    unittest.main()
