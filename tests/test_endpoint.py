import io
import json
import unittest
import urllib.error
import urllib.request
from email.message import Message
from pathlib import Path
from urllib.response import addinfourl
from unittest.mock import patch

from breeze_voice import asr_api, endpoint, text_polisher
from breeze_voice.config import AppConfig


class EndpointTests(unittest.TestCase):
    def test_loopback_and_https(self):
        for base in ("http://localhost:8080/v1", "http://127.0.0.2/v1/",
                     "http://[::1]:8080/v1", "https://service.example/v1"):
            with self.subTest(base=base):
                key = "test-key" if base.startswith("https:") else ""
                url = endpoint.validate_endpoint(base, "/chat/completions", key)
                self.assertEqual(url, base.rstrip("/") + "/chat/completions")
                self.assertEqual(endpoint.validate_endpoint(url, "/chat/completions", key), url)
        self.assertEqual(endpoint.validate_endpoint("https://chat/completions", "/chat/completions", "test-key"),
                         "https://chat/completions/chat/completions")

    def test_rejects_invalid_endpoints(self):
        invalid = (
            ("http://service.example/localhost", "test-key"),
            ("http://localhost.example/v1", "test-key"),
            ("http://192.168.1.10", "test-key"),
            ("http://127.1", ""),
            ("http://2130706433", ""),
            ("http://[::1]service.example", ""),
            ("https://service.example/127.0.0.1", ""),
            ("https://service.example/v1", "  "),
            ("https://localhost@service.example", "test-key"),
            ("http://user:pass@localhost", ""),
            ("http://127.0.0.1%2fservice.example", ""),
            ("http://localhost\\@service.example", ""),
            ("http://localhost:65536", ""),
            ("http://localhost:", ""),
            ("http://[::1", ""),
            ("http://local\nhost", ""),
            ("https://service.example?token=sample", "test-key"),
            ("https://service.example#fragment", "test-key"),
            ("https://service.example", "bad\nkey"),
            ("file:///localhost", ""),
            ("//localhost", ""),
            ("", ""),
        )
        for base, key in invalid:
            with self.subTest(base=base):
                with self.assertRaises(ValueError):
                    endpoint.validate_endpoint(base, "/audio/transcriptions", key)

    def test_environment_key_is_provider_scoped(self):
        with patch.object(asr_api.os, "environ", {"GROQ_API_KEY": "sample-groq", "OPENAI_API_KEY": "sample-openai"}):
            cfg = AppConfig(asr_backend="openai_compatible", llm_backend="openai_compatible")
            cfg.asr_api_base_url = cfg.llm_api_base_url = "https://api.groq.com/openai/v1"
            self.assertEqual(asr_api.resolve_asr_api_key(cfg), "sample-groq")
            self.assertEqual(text_polisher.LocalLLMPolisher(cfg)._resolve_api_key(), "sample-groq")
            for base in ("https://api.groq.com.example", "https://api.groq.com@service.example",
                         "https://service.example/api.groq.com", "http://api.groq.com", "https://[bad"):
                cfg.asr_api_base_url = cfg.llm_api_base_url = base
                self.assertEqual(asr_api.resolve_asr_api_key(cfg), "")
                self.assertEqual(text_polisher.LocalLLMPolisher(cfg)._resolve_api_key(), "")

    def test_redirect_never_sends_second_request(self):
        for code in (301, 302, 303, 307, 308):
            with self.subTest(code=code):
                headers = Message()
                headers["Location"] = "https://elsewhere.example/transcriptions"
                response = addinfourl(io.BytesIO(b""), headers, "http://localhost:8000/v1", code=code)
                response.msg = "Redirect"
                request = urllib.request.Request("http://localhost:8000/v1", data=b"sample", method="POST",
                                                  headers={"Authorization": "Bearer test-key"})
                with patch.object(urllib.request.HTTPHandler, "http_open", return_value=response) as first, \
                     patch.object(urllib.request.HTTPSHandler, "https_open", side_effect=AssertionError("redirected")) as second, \
                     patch.object(urllib.request, "getproxies", return_value={"http": "http://proxy.example"}) as proxies:
                    with self.assertRaises(urllib.error.HTTPError):
                        endpoint.open_without_redirect(request, timeout=1)
                    first.assert_called_once_with(request)
                    second.assert_not_called()
                    proxies.assert_not_called()

    def test_asr_endpoint_validation_before_reading_audio(self):
        with patch.object(Path, "read_bytes", return_value=b"synthetic audio") as read, \
             patch.object(asr_api, "open_without_redirect", return_value=io.BytesIO(b'{"text":"sample"}')) as send:
            for base, key in (("http://cloud.example/localhost", "test-key"), ("https://cloud.example", "")):
                with self.assertRaises(ValueError):
                    asr_api.transcribe_via_openai_compatible(Path("synthetic.wav"), base, "model", key)
            read.assert_not_called()
            send.assert_not_called()
            text, _ = asr_api.transcribe_via_openai_compatible(Path("synthetic.wav"), "http://[::1]:8000/v1", "model", "")
            self.assertEqual(text, "sample")
            req = send.call_args.args[0]
            self.assertEqual(req.full_url, "http://[::1]:8000/v1/audio/transcriptions")
            self.assertIsNone(req.get_header("Authorization"))

    def test_gemini_model_and_destination(self):
        reply = {"candidates": [{"content": {"parts": [{"text": "sample"}]}}]}
        with patch.object(Path, "read_bytes", return_value=b"synthetic audio") as read, \
             patch.object(asr_api, "open_without_redirect", return_value=io.BytesIO(json.dumps(reply).encode())) as send:
            for model in ("models/../other", "gemini/foo", "gemini?key=x", "//elsewhere.example", "gemini#x"):
                with self.assertRaises(ValueError):
                    asr_api.transcribe_via_gemini(Path("synthetic.wav"), model, "test-key")
            with self.assertRaises(ValueError):
                asr_api.transcribe_via_gemini(Path("synthetic.wav"), "gemini-2.5-flash-lite", "")
            read.assert_not_called()
            send.assert_not_called()
            text, _ = asr_api.transcribe_via_gemini(Path("synthetic.wav"), "models/gemini-2.5-flash-lite", "test-key")
            self.assertEqual(text, "sample")
            req = send.call_args.args[0]
            self.assertEqual(req.full_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-lite:generateContent")
            self.assertEqual(req.get_header("X-goog-api-key"), "test-key")

    def test_polisher_uses_validated_destination(self):
        cfg = AppConfig(llm_backend="openai_compatible", full_rewrite=True, enforce_traditional_chinese=False)
        model = text_polisher.LocalLLMPolisher(cfg)
        raw = "這是一個可選功能"
        revised = "這是一個科學功能"
        reply = {"choices": [{"message": {"content": revised}}]}
        with patch.object(model, "_resolve_api_key", return_value=""), \
             patch.object(text_polisher, "open_without_redirect", return_value=io.BytesIO(json.dumps(reply).encode())) as send:
            cfg.llm_api_base_url = "https://service.example/localhost"
            self.assertEqual(model.polish(raw)[0], raw)
            self.assertFalse(model.polish(raw)[2])
            send.assert_not_called()
            cfg.llm_api_base_url = "http://localhost:8000/v1"
            final, _, used = model.polish(raw)
            self.assertEqual(final, revised)
            self.assertTrue(used)
            self.assertEqual(send.call_args.args[0].full_url, "http://localhost:8000/v1/chat/completions")
        cfg.llm_backend = "local"
        with patch.object(model, "wait_until_ready", return_value=True), \
             patch.object(text_polisher, "open_without_redirect", return_value=io.BytesIO(json.dumps(reply).encode())) as send:
            self.assertEqual(model.polish(raw)[0], revised)
            self.assertEqual(send.call_args.args[0].full_url, f"http://127.0.0.1:{cfg.llm_port}/v1/chat/completions")


if __name__ == "__main__":
    unittest.main()
