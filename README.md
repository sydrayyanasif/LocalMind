# LocalMind

Local document research with Ollama. On Windows double-click Start.cmd. Both python app.py and python studio.py open the same browser workspace. Keep the console open. If the browser does not open, copy the local address from the console. Stop with Ctrl+C. The older Tk interface is available explicitly with python app.py --desktop.

## First use on a new computer

Use Python 3.10+ with pip, install Ollama, and run

    python -m pip install -r requirements.txt
    ollama pull qwen2.5:3b
    ollama pull all-minilm
    python app.py

The reader prefers the local Codex Python runtime when present. For tests install reportlab in the reader interpreter and run python -m unittest.

## Research workflow

Drop trusted PDFs, Word, PowerPoint or Excel files into the library. Select sources with the checkboxes. Ask uses BM25 and local embeddings, with keyword fallback for files over 400 passages or if embeddings are unavailable. Find evidence returns passages without generating answers. Compare two displays excerpts side by side. Summaries sample up to six passages, including at least one per selected source. Select up to six files per summary. Questions are limited to 1,500 characters. These modes do not exhaustively audit large documents. Check generated claims and citations. Scans need OCR. Excel uses cached values and assumes the first populated row holds headers.

Each question is independent. Export chat before refreshing or closing your tab. New chat clears displayed turns. Removing a source does not erase past answers. The server holds extracted text and vectors in memory until stopped. Temporary files are written under the project during import. Abrupt termination may leave temporary folders. Logs may include file names. The web server listens on loopback only. Use on a trusted computer.

## Checks

Run python -m unittest for offline checks. For the browser test, make the Node playwright package available, install Edge and the test reader dependencies, and start Ollama with both models installed. Run python check_ui.py. On Windows this starts Start.cmd in managed mode, tests a temporary session in headless Edge, verifies the exported chat, and stops the server. Use --quick to check only startup, layout and drafts.

[Sample result from the browser test](preview.png) shows the Compare files view. To see it, upload two files, select both, choose Compare files and press Send. A fresh workspace starts with an empty library.

## Limits

100 MB per file, 90 seconds per extraction, 3 million extracted characters per document, 5 million characters and 50,000 passages per library. Legacy DOC, PPT and XLS need installed desktop Office and permission to run convert.ps1 on Windows. Close PowerPoint before importing PPT. If conversion fails save a modern copy.

MIT license applies to the project. Model licenses apply separately.
