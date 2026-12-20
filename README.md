# Extracteur de documents

Command-line tool that extracts specific information from PDFs and images (invoices, receipts, forms...) and stores it in a structured **Excel spreadsheet**, powered by the [Groq](https://console.groq.com) API.

You list the fields you want to extract (e.g. `Invoice number, Date, Total amount`), and each one becomes a column in the Excel file.

![Tests](https://github.com/<votre-compte>/extracteur-documents/actions/workflows/ci.yml/badge.svg)

## Features

- Keyboard menu: arrow keys to navigate, Enter to select (Run extraction, Continue extraction, Quit).
- `documents/`, `resultats/` and `session/` folders **created automatically** at launch.
- Automatic installation of dependencies on first launch.
- Images (PNG, JPG, WEBP, BMP, TIF, GIF) and PDFs, both text-based and scanned (subfolders are supported).
- Structured Excel output: source file (clickable link), **page(s)** for PDFs, one column per requested field, and a status column. A tooltip on each cell shows the exact page of the value.
- Groq rate limit handling: per-minute limits (automatic wait with countdown) and per-day limits (clean stop with saved progress).
- **Resume**: after Ctrl+C, a network drop or a reached limit, "Continue extraction" picks up exactly where the program stopped.
- Windows `.exe` build with a double-click (`build_exe.bat`).

## Installation

Requirements: Python 3.9 or newer (3.10 to 3.12 recommended) and a [Groq API key](https://console.groq.com/keys).

```bash
git clone https://github.com/<votre-compte>/extracteur-documents.git
cd extracteur-documents
python main.py
```

On first launch, missing dependencies are installed automatically. To install them manually: `pip install -r requirements.txt`.

## Usage

1. Run `python main.py` (or `python -m extracteur`).
2. Put your PDFs and images in the `documents/` folder (created automatically).
3. Select **Run extraction**: paste your Groq API key, then list the fields to extract, separated by commas.
4. Get `resultats/extraction.xlsx` (updated after each document).

Ctrl+C can interrupt at any time; progress is saved after each document.

### Excel file

| Column        | Content                                                            |
| ------------- | ------------------------------------------------------------------ |
| File          | Name of the source document (clickable link)                       |
| Page(s)       | PDFs: pages where the information was found; images: "Image"       |
| _your fields_ | One column per requested field (tooltip = exact page of the value) |
| Status        | `OK` (+ notes) or `ERROR: reason`                                  |

Links to the documents are relative: keep `resultats/` and `documents/` side by side.

### Step-by-step guide (no Python needed)

1. Download **Extracteur.exe** (link below).
2. Place it in an empty folder, for example `Desktop\Extracteur`.
3. Double-click it: the `documents`, `resultats` and `session` folders are created automatically.
4. Copy your PDFs and images into the `documents` folder.
5. In the menu, select **Run extraction** with the arrow keys, then press Enter.
6. Paste your Groq API key (create one at [console.groq.com/keys](https://console.groq.com/keys)).
7. Type the fields to extract, separated by commas (e.g. `Invoice number, Date, Total amount`).
8. At the end, open `resultats\extraction.xlsx`.

If the extraction is interrupted, relaunch the program and select **Continue extraction**.

## 📥 Download the program (Windows)

**[⬇️ Download Extracteur.exe](https://github.com/<votre-compte>/extracteur-documents/releases/latest/download/Extracteur.exe)**

No installation required: double-click the downloaded file.

> **Windows warning**: on first launch, Windows SmartScreen may show "Windows protected your PC". Click **More info**, then **Run anyway**. This message appears for every unsigned program and does not mean there is a problem.

## Error handling

| Situation                                    | Behavior                                                         |
| -------------------------------------------- | ---------------------------------------------------------------- |
| Per-minute request or token limit            | Clear message, countdown, automatic resume                       |
| Per-day limit, or wait longer than 15 min    | Clean stop, progress saved, wait time shown                      |
| Request too large for your plan              | Automatic reduction (fewer pages, smaller images)                |
| Network drop / Groq server unavailable       | 5 retries with increasing delays, then stop with saved progress  |
| Invalid key / retired model                  | Clear message; an alternative available model is proposed        |
| Unreadable PDF/image, password-protected PDF | Document marked `ERROR`, the others continue (retried on resume) |
| Excel file open in Excel                     | Updated at the end; option to retry or save under another name   |

## Project structure

```
extracteur-documents/
├── main.py                  Entry point
├── extracteur/
│   ├── cli.py               Launch (terminal, dependencies, application)
│   ├── bootstrap.py         Automatic dependency installation
│   ├── config.py            Settings and folder paths
│   ├── ui.py                Arrow-key menu, input, countdown
│   ├── storage.py           Folders, settings, progress state (resume)
│   ├── documents.py         Reading images and PDFs (text or scan)
│   ├── groq_client.py       API calls, errors and rate limits
│   ├── extraction.py        Prompt, response parsing, document processing
│   ├── excel.py             Excel export
│   ├── app.py               Main menu, extraction loop
│   └── errors.py            Internal exceptions
├── tests/                   Automated tests (pytest, no network calls)
├── build_exe.bat            Builds Extracteur.exe (PyInstaller)
├── requirements.txt         Runtime dependencies
├── requirements-dev.txt     + pytest, pyflakes, pyinstaller
└── .github/workflows/ci.yml Automated tests on GitHub
```

Folders created at launch (ignored by Git):

```
documents/   your files to analyze
resultats/   extraction.xlsx
session/     etat.json (progress) and config.json (API key if saved)
```

## Settings

In `extracteur/config.py`: default model (`MODELE_PAR_DEFAUT`), number of PDF pages analyzed (`MAX_PAGES_PDF`), number of images per request, delays and retries. The `EXTRACTEUR_HOME` environment variable lets you choose another working folder. If the program folder is not writable, folders are created in `Extracteur_documents` in your user folder.

> The default model is a vision model from Groq. Groq's catalog evolves: if it is no longer available with your key, the program lets you choose another one.

## Security

- If you choose to save your API key, it is stored **in plain text** in `session/config.json`. This folder is excluded from Git by `.gitignore`: never publish it.
- Documents are sent to the Groq API for analysis: only process documents you are allowed to send there.

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest            # tests (no network calls, no key needed)
python -m pyflakes extracteur main.py
```

To build the Windows executable: double-click `build_exe.bat` → `dist\Extracteur.exe` (working folders are created next to the executable). Some antivirus software wrongly flags PyInstaller `.exe` files.

## License

This project is distributed under the MIT License. See the [LICENSE](LICENSE) file.
