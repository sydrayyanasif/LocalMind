# LocalMind browser demo

[Explore the desktop retrieval benchmark](https://sydrayyanasif.github.io/LocalMind/benchmark.html) · [Reproduce the results](https://github.com/sydrayyanasif/LocalMind#reproduce-the-benchmark)

[Try the demo](https://sydrayyanasif.github.io/LocalMind/) · [Desktop application and setup](https://github.com/sydrayyanasif/LocalMind/tree/main)

This branch hosts a standalone browser edition of the LocalMind 2.0 workspace. Choose **Try two sample documents** to compare two fictional library policies, or open your own trusted files. The demo reads text PDFs (up to 150 pages), DOCX, PPTX, XLSX, TXT and Markdown. Each file can be up to 10 MB. Scans need OCR first.

All parsing, BM25 ranking, sentence extraction and chat history run in the current tab. Reloading clears the session. Summaries use sampled sentences. The desktop edition on main adds Ollama, optional Groq, embeddings and SQLite persistence.

To run locally, serve the folder with python -m http.server 8000 --bind 127.0.0.1 and open http://127.0.0.1:8000/.

This branch includes PDF.js 5.4.624 (PDFJS-LICENSE.txt) and fflate 0.8.2 (FFLATE-LICENSE.txt).
