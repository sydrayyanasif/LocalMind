# LocalMind 3.0

[Browser demo](https://sydrayyanasif.github.io/LocalMind/) · [Interactive retrieval benchmark](https://sydrayyanasif.github.io/LocalMind/benchmark.html) · [Download the results](https://sydrayyanasif.github.io/LocalMind/benchmark.csv)

## Reproduce the benchmark

After installing the dependencies below, start Ollama, run `ollama pull all-minilm` and then `python benchmark.py`. The script writes `benchmark.csv` and `benchmark.json` in your current directory. It uses synthetic data and makes no generation requests.

The desktop Find evidence engine searches 12 synthetic passages. Each has one direct question and one paraphrase. Six additional questions have no supporting passage. The keyword run uses LocalMind's BM25 ranking and reranking. The hybrid run adds MiniLM embeddings computed in batches and scored in memory. Both use the same questions and passages. Rank zero means the expected passage did not appear in the five returned slots or the question had no target. The retrieved column lists passage IDs in order.

Both methods ranked the expected passage first for all 12 direct questions. On paraphrases, the expected passage appeared in the first three results for **2/12 with keywords** and **11/12 with hybrid search**. On unsupported questions, keyword search returned passages for 5/6 and hybrid for 6/6. These small, hand-written examples measure retrieval only. They do not evaluate document parsing, generated answers or citation correctness.

## Desktop application

The desktop cache now records the embedding model, application-managed revision, dimension, normalization policy, byte order and passage count. Existing libraries keep their text and history. Missing metadata, incompatible vectors and malformed lengths fall back to keyword search. Retain your originals. To restore hybrid search, remove and reimport affected documents with the local model running. Increment the revision in storage.py when replacing weights or preprocessing under the same model name.

### Offline abstention diagnostic

Run `python evaluate_abstention.py` without a model server. In the saved study the keyword and hybrid methods abstained on 1/6 and 0/6 absent queries respectively. The separate diagnostic calibrates a lexical coverage gate on two synthetic scenes and measures it on four disjoint scenes with near matches and contradictory statements. A contradiction requires retrieving both source passages.

| Diagnostic | Complete source coverage | No-answer accuracy | Relevant sources among returned passages on answerable questions |
| --- | --- | --- | --- |
| Keyword baseline | 4/4 | 0/4 | 6/8 |
| 75% coverage gate | 1/4 | 4/4 | 1/2 |

The gate rejects too many supported questions to enable by default. This measures retrieved source IDs. It does not verify generated claims or estimate generalization. The browser demo uses a separate in-memory lexical engine with per-upload follow-up isolation.

LocalMind is an MIT-licensed desktop research tool. Search documents locally with Python and a browser. It uses the LangChain Ollama integration for local embeddings and Ollama for generated answers. No account or paid API is required. Existing indexes use the same embedding model and do not need to be rebuilt.

Local document research with Ollama. On Windows double-click Start.cmd. Both python app.py and python studio.py open the same browser workspace. Keep the console open. If the browser does not open, copy the local address from the console. Stop with Ctrl+C. The older Tk interface is available explicitly with python app.py --desktop.

## First use on a new computer

Use Python 3.11 or newer with pip. From the project directory on Windows, run

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    .\Start.cmd

On Linux or macOS, run

    python3 -m venv .venv
    .venv/bin/python -m pip install -r requirements.txt
    .venv/bin/python app.py

Import a text-based PDF and try **Find evidence**. Keyword search works without model downloads. Document extraction runs in the same Python environment as the app.

### Optional local AI

Install and start [Ollama](https://github.com/ollama/ollama), then download the two models before importing documents for semantic search.

    ollama pull qwen2.5:1.5b
    ollama pull all-minilm

When the 1.5B default is missing at launch, LocalMind can use an installed qwen2.5:3b. To keep using an existing local model, set the environment variable before launch. For example, in PowerShell run `$env:LOCALMIND_MODEL = "qwen2.5:3b"` then `.\Start.cmd`. The model dialog shows the configured model. Check the license of any alternative model. Changing the answer model leaves the existing MiniLM index intact. For keyword-only imports, remove and reimport the originals after installing MiniLM to enable embeddings for eligible files.

### Optional Groq answers in the browser

Start LocalMind, click **Local ▾** in the header, then choose **Groq · GPT-OSS 20B** or **120B**. Paste a Groq key in the masked field, review the disclosure, tick the consent box and select **Verify and use Groq**. Verification checks the [Groq model list](https://console.groq.com/docs/models). If you already set `GROQ_API_KEY` before starting the app, leave the field empty.

The browser starts in Local mode on every page load. A pasted key stays in tab memory and travels to the loopback server for verification and Groq requests. LocalMind does not write it to the library, logs or exported chats. Switch back to Local or reload to clear it. An environment variable remains available to the server until you unset it and restart. Use a trusted browser and computer.

**Cloud privacy** — Ask, Summarize and Compare can send questions, source labels including filenames, retrieved excerpts and up to three consecutive relevant Groq chat turns to Groq. This can include sensitive text or the entire contents of short documents. Usage is subject to your Groq account limits and pricing. Extraction, search and embeddings stay on this computer. Find evidence never calls Groq. Groq works with keyword retrieval alone if Ollama is absent. The classic Tk window stays local.

The answer shows the model and total tokens when Groq reports usage. The optional Ollama fallback retries failed generation locally and marks the result. A retry cannot undo a request already sent to Groq.

## Local assistant

Chat with no files to brainstorm, practice an interview or plan a project. Select sources to include relevant passages. Local assistant uses Ollama only and can use general knowledge. Choose Ask sources for document-only answers.

Type "Remember that I prefer short answers" and review the note before pressing Save. Open Memory to add, edit, disable or forget notes. Up to five notes are matched by word overlap with recency as a tie-breaker. Disabling memory stops note lookup. A previous message may still contain remembered details. Start a new chat to reset recent context.

The assistant cannot run commands, control applications or access arbitrary files. Notes are stored unencrypted alongside chats. Delete notes and conversations separately.

## Research workflow

Drop trusted PDFs, Word, PowerPoint or Excel files into the library. Select sources with the checkboxes. Ask uses BM25 and local embeddings, with keyword fallback for files over 400 passages or if embeddings are unavailable. Find evidence returns passages without generating answers. Compare two displays excerpts side by side. Summaries sample up to six passages, including at least one per selected source. Select up to six files per summary. Questions are limited to 1,500 characters. These modes do not exhaustively audit large documents. Check generated claims and citations. Excel uses cached values and assumes the first populated row holds headers.

Image-only PDF pages can be read locally with Tesseract OCR and its English language data installed. Install Tesseract from its [official installation guide](https://tesseract-ocr.github.io/tessdoc/Installation.html), then restart LocalMind. The Python dependencies include PDF rendering. OCR pages are labeled in citations, and recognition can contain mistakes. OCR is limited to 30 scanned pages per file. The System button shows whether the OCR executable and local models are available. Text already embedded in a page is used as-is, so mixed text-and-image pages may need a separate OCR pass.

For document questions, the selected model picks passage IDs. LocalMind checks these IDs and quotes the source text. Summaries and comparisons are extractive. Unsupported questions can return a missing-evidence message or related excerpts. An excerpt can still be irrelevant or incomplete. Structured fields and calendar-month estimates are calculated locally. LocalMind loads up to 100 recent turns from the current chat. General conversation sends the eight most recent turns and up to four older relevant messages, selected by word overlap and, for explicit references to earlier discussion, local embedding similarity. Document evidence selection uses up to eight recent questions. Follow-ups remain scoped to the same mode and unchanged selection of sources. Start a new chat to reset context. Ranking combines keywords and semantic similarity with query coverage, phrase and number matches. Click a numbered citation to expand the extracted passage and, when available, its matching excerpt. Highlights do not establish that the answer is correct.

## Persistence and privacy

LocalMind maintains a local sqlite-vec index at `vectors.sqlite3` alongside the library database. It reuses existing embeddings and rebuilds the index when sources change. Removing a source removes its vector entries as well. If the vector index cannot be opened, LocalMind falls back to its existing local search. This index also contains extracted text and is unencrypted.

Extracted passages, vectors and chat history are saved in an unencrypted SQLite database at %USERPROFILE%\Documents\LocalMindData\library.sqlite3 on Windows and ~/.localmind/library.sqlite3 on other systems. Choose another folder by setting LOCALMIND_DATA before launching. Avoid cloud-synced folders for private material. Use one running instance at a time. Keep this folder out of public repositories and shared archives. Documents uploaded to the previous session-only version need to be added again.

New chat keeps previous conversations under Recent chats. Removing a source deletes its index but keeps the excerpts in saved conversations. Delete those conversations separately using the delete button. Original files are never modified. Temporary uploads are written under the project during import. Abrupt termination may leave temporary folders. Logs may include file names. The server listens on loopback only. Use on a trusted computer.

## Checks

Run `python -m unittest` for offline tests. With the development dependencies installed and Ollama running, run `python evaluate_local.py` for an end-to-end check. It opens a temporary library, imports synthetic PDF, Word, PowerPoint and Excel files, and checks answers, follow-ups and citation scope. The script reports individual timings and exits with an error if an expectation fails. See [Contributing](CONTRIBUTING.md) for optional browser checks.

The assistant checks the indexed text before reusing conversation history. Replacing a file with different content resets follow-up context even if the filename stays the same. Older chats without source fingerprints remain readable. Ask a fresh question to establish context in those chats.

For spreadsheet target comparisons, use a single identifying column such as Region, an Actual column and one Target, Goal or Quota column. Use plain numbers in the same units. A follow-up such as "And as a percentage?" uses the same row. Ambiguous matches need clarification.

Run `python evaluate_multi.py` and `python evaluate_multi.py --mode ask` to test multi-file follow-ups in both modes. The checks use an isolated library and verify which files each answer cites.

Comparisons can calculate differences for explicitly labeled durations and compare target attainment across spreadsheet rows. Calendar months are not converted into days. When two sources give different durations for the same subject, verify which version applies. Resume comparisons count months covered by dated employment entries, and the internship breakdown depends on explicit internship labels.

## Limits

100 MB per file, 90 seconds per extraction, 3 million extracted characters per document, 5 million characters and 50,000 passages per library. Legacy DOC, PPT and XLS require [LibreOffice](https://www.libreoffice.org/). Install it in the standard location or put soffice on PATH. Conversion uses a temporary profile and a 60-second timeout. If conversion fails, save a modern copy.

## Licensing

The [MIT license](LICENSE) covers LocalMind. External software and model weights are installed separately under their upstream licenses. The default configuration uses the weights for [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) and [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). The source archive does not distribute models, training datasets, Python packages or LibreOffice.
