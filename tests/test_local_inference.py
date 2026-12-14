"""Regression checks for verified installs and dictation's submit policy."""
import hashlib
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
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
        self.transcript = self.module.RUNTIME / 'transcript.txt'
        self.transcript.write_text('stale text')
        self.module.save_state({'mode': 'hold', 'transcript': str(self.transcript)})

    def test_success_types_then_submits_once(self):
        with patch.object(self.module, 'command', return_value=json.dumps({'status': 'ok', 'text': 'hello'})), \
                patch.object(self.module.time, 'sleep'), \
                patch.object(self.module.subprocess, 'run') as run:
            self.module.release()
        self.assertEqual([call.args[0] for call in run.call_args_list], [
            [self.module.WTYPE, '--', 'hello'], [self.module.WTYPE, '-k', 'Return']])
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


if __name__ == '__main__':
    unittest.main()
