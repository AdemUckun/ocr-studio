# OCR Studio

A Linux desktop utility for screen-region text recognition and translation using PySide6, PaddleOCR, Tesseract and Ollama-compatible models.

## Features
- Window, full-screen and user-selected region capture
- OCR engine selection, multi-language support and translated text overlay
- Local model integration and configurable recognition profiles

## Setup
Python 3.12, Linux/X11, wmctrl and Tesseract are recommended. Create a virtual environment and install the requirements:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m ocr_studio.app
```

Optional GPU and model endpoints require separate configuration. No personal configuration, captured screen data, logs, model weights or credentials are included.

## Status
AI-assisted personal project. Selected configuration tests passed on the development machine. Broader GPU and multi-monitor integration testing is still in progress.
