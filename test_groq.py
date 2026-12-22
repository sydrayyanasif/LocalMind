import io
import json
import unittest
from unittest.mock import patch

import app
import groq_client
import studio


class GroqTests(unittest.TestCase):
    def setUp(self):
        self.model = groq_client.MODELS[0]
        self.payload = dict(provider="groq", model=self.model, apiKey="synthetic",
                            consent=True, mode="ask", names=["a.pdf"], q="revenue")
        rows = [("a.pdf / page 1", "Revenue 45", app.terms("Revenue 45"))]
        docs = patch.dict(studio.docs, {"a.pdf": (rows, [])}, clear=True)
        docs.start()
        self.addCleanup(docs.stop)
        network = patch("groq_client.http.client.HTTPSConnection")
        self.connection = network.start().return_value
        self.addCleanup(network.stop)

    def reply(self, data, status=200):
        response = io.BytesIO(data)
        response.status = status
        self.connection.getresponse.return_value = response

    def test_check(self):
        self.reply(json.dumps({"data":[{"id":self.model}]}).encode())
        groq_client.check(self.model, "synthetic")
        self.assertEqual(self.connection.request.call_args.args[:2], ("GET","/openai/v1/models"))

    def test_cloud_stream(self):
        self.reply(b'data: {"choices":[{"delta":{"content":"{\\\"status\\\":\\\"supported\\\",\\\"ids\\\":[1]}"}}]}\n'
                   b'data: {"choices":[{"delta":{},"finish_reason":"stop"}],"x_groq":{"usage":{"total_tokens":21}}}\n'
                   b'data: [DONE]\n')
        earlier = dict(mode="ask", names=["a.pdf"], q="private", answer="private")
        events = []
        result = studio.query(self.payload, [earlier], events.append)
        self.assertEqual(result["usage"]["total_tokens"], 21)
        self.assertFalse(any("token" in event for event in events))
        self.assertIn("Revenue 45", result["answer"])
        body = self.connection.request.call_args.args[2]
        self.assertNotIn("private", body)
        self.assertIn("Revenue 45", body)
        self.assertNotIn("synthetic", json.dumps(result)+body)

    def test_no_cloud_without_consent(self):
        with self.assertRaises(ValueError):
            studio.query(dict(self.payload, consent=False))
        studio.query(dict(self.payload, mode="search"))
        with patch("studio.ollama", return_value={"response":"local"}):
            studio.query(dict(self.payload, provider="local"))
        self.connection.request.assert_not_called()

    def test_fallback(self):
        self.reply(b'data: {"choices":[{"delta":{"content":"partial"}}]}\n')
        events = []
        with patch("studio.ollama", return_value={"response": '{"status":"supported","ids":[1]}' }):
            result = studio.query(dict(self.payload, fallback=True), notify=events.append)
        self.assertIn("reset", events[-1])
        self.assertIn("Revenue 45", result["answer"])
        self.assertNotIn("partial", str(events))
        self.assertEqual(result["provider"], "local")

    def test_error_redacted(self):
        self.reply(b"synthetic", 401)
        with self.assertRaisesRegex(groq_client.GroqError, "^Groq rejected the key.$"):
            studio.query(self.payload)
