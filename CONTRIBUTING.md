# Contributing to LocalMind

Use a project virtual environment as described in the README. Activate it in PowerShell with `.\.venv\Scripts\Activate.ps1` or on Linux and macOS with `source .venv/bin/activate`. Then run

    python -m pip install -r requirements-dev.txt
    python -m unittest

The offline tests generate synthetic documents. The desktop test needs Tk and a display. On headless Linux install Tk, Xvfb and xauth and run `xvfb-run -a python -m unittest`. The legacy conversion test simulates the LibreOffice command. For conversion changes, also try real DOC, PPT and XLS samples with LibreOffice installed.

## Browser checks

With Node.js and npm installed, run

    npm install --no-save playwright
    npx playwright install chromium --only-shell
    python check_ui.py --quick

For the full check, start Ollama with both models and run `python check_ui.py`. The check uses a temporary library and headless Chromium.

## Pull requests

Explain the problem and include a regression test where possible. Keep keyword search usable without Ollama. Use synthetic documents and remove private paths, logs, database files and chat content from examples. Describe any new dependency and its license. Submit contributions under the project's MIT license.
