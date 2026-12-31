import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
script = ROOT / 'scripts' / 'transcribe.py'
spec = importlib.util.spec_from_file_location('transcribe', script)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class TestTranscriber(unittest.TestCase):
    def test_plan_no_network_and_chunk_boundary(self):
        self.assertEqual(m.plan(601, 600)['chunks'], 2)
        self.assertEqual(m.plan(600, 600)['chunks'], 1)
        self.assertEqual(m.plan(600, 600)['network_requests'], 0)

    def test_invalid_plan(self):
        for duration, seconds in [(0, 600), (-1, 600), (float('nan'), 600), (100, 0), (100, 1801)]:
            with self.subTest(duration=duration, seconds=seconds), self.assertRaises(ValueError):
                m.plan(duration, seconds)

    def test_mocked_upload_order(self):
        with tempfile.TemporaryDirectory() as d:
            parts = [Path(d) / f'{i}.mp3' for i in range(2)]
            for p in parts:
                p.write_bytes(b'synthetic fixture')
            client = Mock()
            client.audio.transcriptions.create.side_effect = [SimpleNamespace(text='first'), SimpleNamespace(text='second')]
            self.assertEqual(m.transcribe_parts(client, parts, 'example', 'en'), ['first', 'second'])
            self.assertEqual(client.audio.transcriptions.create.call_count, 2)
            self.assertTrue(client.audio.transcriptions.create.call_args.kwargs['file'].closed)

    def test_output_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            result = Path(d) / 'output'
            m.write_results(result, ['one', 'two'])
            self.assertEqual(json.loads((result / 'transcript.json').read_text())['parts'], ['one', 'two'])
            with self.assertRaises(FileExistsError):
                m.write_results(result, ['wrong'])

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg not installed')
    def test_real_offline_preparation(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d) / 'silence.wav'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'anullsrc=r=16000:cl=mono', '-t', '2', str(source)], check=True)
            before = source.read_bytes()
            run = subprocess.run([sys.executable, str(script), str(source)], check=True, capture_output=True, text=True)
            info = json.loads(run.stdout)
            self.assertEqual(info['network_requests'], 0)
            self.assertAlmostEqual(info['duration_seconds'], 2, places=1)
            out = Path(d) / 'chunks'
            run = subprocess.run([sys.executable, str(script), str(source), '--prepare', str(out)], check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(run.stdout)['prepared_chunks'], 1)
            self.assertEqual(before, source.read_bytes())


if __name__ == '__main__':
    unittest.main()
