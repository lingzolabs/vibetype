"""Real Unix-socket preview integration, using --fake-asr and no microphone."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "frontend" / "common"))
from vibetype_client import JsonRpcClient, AUDIO_FORMAT, write_silence_wav
from vibetype_settings import preview_text


class PreviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vt-preview-")
        self.addCleanup(self.tmp.cleanup)
        self.runtime = Path(self.tmp.name)
        self.socket = str(self.runtime / "backend.sock")
        env = dict(os.environ, XDG_RUNTIME_DIR=str(self.runtime),
                   XDG_CONFIG_HOME=str(self.runtime), VIBETYPE_DATA_DIR=str(ROOT / "data"))
        self.env = patch.dict(os.environ, {"XDG_RUNTIME_DIR": str(self.runtime)})
        self.env.start()
        self.addCleanup(self.env.stop)
        backend = os.environ.get("VIBETYPE_TEST_BACKEND", str(ROOT / "build/bin/vibetype-backend"))
        self.log = (self.runtime / "backend.log").open("w")
        self.addCleanup(self.log.close)
        self.proc = subprocess.Popen([backend, "--fake-asr", "--fake-text", "嗯，github",
                                      "--socket", self.socket], env=env,
                                     stdout=self.log, stderr=self.log)
        self.addCleanup(self.stop_backend)
        deadline = time.monotonic() + 5
        while not Path(self.socket).exists():
            if self.proc.poll() is not None or time.monotonic() > deadline:
                self.fail("backend did not become ready")
            time.sleep(0.01)
        self.client = JsonRpcClient(self.socket)
        self.addCleanup(self.client.close)

    def stop_backend(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)

    def test_preview_uses_unsaved_config_without_mutating_sessions_or_files(self):
        hello = self.client.call("vibetype.hello")
        self.assertIn("text_preview", hello["features"])
        self.assertEqual(preview_text(self.socket, "嗯，github", {}), "嗯，github")
        self.assertEqual(preview_text(self.socket, "嗯，github", {"enabled": True}), "GitHub")
        self.assertEqual(preview_text(self.socket, "嗯，github", {}), "嗯，github")
        self.assertFalse((self.runtime / "vibetype/text-processing.json").exists())
        notifications = []
        self.client.add_notify_handler(lambda method, params: notifications.append((method, params)))
        session = "preview-no-side-effects"
        self.client.call("vibetype.startSession", {"session_id": session, "audio_format": AUDIO_FORMAT})
        wav = self.runtime / "vibetype" / session / "segment.wav"
        write_silence_wav(wav, 200)
        self.client.call("vibetype.transcribeSegment", {"session_id": session, "segment_index": 0,
                                                       "wav_path": str(wav), "duration_ms": 200})
        self.client.call("vibetype.finishSession", {"session_id": session, "segment_count": 1})
        finals = [params for method, params in notifications if method == "vibetype.finalResult"]
        self.assertEqual([item["text"] for item in finals], ["嗯，github"])

    def test_preview_custom_aliases_and_per_rule_switches(self):
        config = {"enabled": True, "filler_removal": {"enabled": False},
                  "aliases": [{"canonical": "Example", "aliases": ["例子"]}]}
        self.assertEqual(preview_text(self.socket, "嗯，例子", config), "嗯，Example")

    def test_invalid_or_oversized_preview_is_rejected(self):
        for params in ({}, {"text": 12}, {"text": "hello", "config": []},
                       {"text": "x" * 16385},
                       {"text": "hello", "config": {"extra": "x" * 65537}}):
            with self.subTest(params_type=list(params)):
                with self.assertRaises(RuntimeError):
                    self.client.call("vibetype.previewText", params, timeout=2)
        self.assertEqual(preview_text(self.socket, "hello", {}), "hello")


if __name__ == "__main__":
    unittest.main()
