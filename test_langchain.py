import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
import studio


class LangChainTests(unittest.TestCase):
    def test_batch_uses_local_langchain_embeddings(self):
        cls = MagicMock()
        cls.return_value.embed_documents.return_value = [[0.1, 0.2], [0.3, 0.4]]
        with patch.dict("sys.modules", {"langchain_ollama": SimpleNamespace(OllamaEmbeddings=cls)}):
            vectors = studio.vectors(["first", "second"])
        self.assertEqual(len(vectors), 2)
        cls.assert_called_once()
        self.assertEqual(cls.call_args.kwargs["model"], "all-minilm")
        cls.return_value.embed_documents.assert_called_once_with(["first", "second"])

    def test_incomplete_batch_is_rejected(self):
        cls = MagicMock()
        cls.return_value.embed_documents.return_value = [[0.1]]
        with patch.dict("sys.modules", {"langchain_ollama": SimpleNamespace(OllamaEmbeddings=cls)}), self.assertRaises(ValueError):
            studio.vectors(["first", "second"])
