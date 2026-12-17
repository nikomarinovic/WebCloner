<h1 align="center">
  <img src="public/logo.png" alt="WebCloner Logo" width="96" />
  <br />
  WebCloner
</h1>

<p align="center">
  Clone selected pages from public websites into compact offline static snapshots.
</p>

---

## What is WebCloner?

**WebCloner is a full‑site replication tool designed for educational analysis and offline browsing:**

- Crawls **all internal pages** automatically  
- Saves the selected HTML pages and combines their CSS into one stylesheet
- Saves images in a shared `images/` folder and embeds fonts in the stylesheet
- Rebuilds complete website structure locally  
- Rewrites navigation for fully offline browsing  
- Can capture JavaScript-rendered pages with Playwright

**`A complete static mirror of any publicly accessible website.`**

---

## Quick Start

After installing the requirements below, open a terminal in the project folder
and run:

```bash
python3 main.py
```

The guided setup asks for a website URL and lets you choose the page limit,
JavaScript rendering, and output folder. You do not need to pass command-line
options for a standard run.

---

## How It Works

Getting started with WebCloner is fast:

1. **Crawl Website** — Discovers and queues all internal pages  
2. **Fetch Content** — Downloads HTML using requests or Playwright  
3. **Extract Resources** — Combines CSS, saves images, and embeds fonts
4. **Rewrite Links** — Converts crawled navigation to local paths
5. **Generate Snapshot** — Writes one HTML file per selected page and a shared stylesheet

> [!TIP]
> Use `--max-pages` when testing large websites to avoid long crawls.

The crawler treats `www` and non-`www` hosts as aliases, avoids fetching the
same page twice through those aliases, and stores pages with different query
strings separately. Dynamic mode can capture a rendered DOM even if a site
keeps background network requests open.

---

## Installation

### macOS / Linux

```bash
git clone https://github.com/nikomarinovic/WebCloner.git
cd WebCloner
```

```bash
python3 -m pip install -r requirements.txt
```

# Optional (for dynamic JS websites)

```bash
pip install playwright
playwright install chromium
```

### Windows (PowerShell)

```bash
git clone https://github.com/nikomarinovic/WebCloner.git
cd WebCloner
```

```bash
python -m pip install -r requirements.txt
```

# Optional (for dynamic JS websites)

```bash
pip install playwright
playwright install chromium
```

---

## Usage

### Guided terminal mode

Run `python3 main.py` without a URL to start the guided setup. Enter a website
URL (a page URL is okay), then choose to clone that page only, the whole site,
or a limited number of pages. Most users can answer `n` to JavaScript rendering.
The generated site is saved under `./output` by default.

### Clone entire site

```bash
python main.py https://example.com
```

### Limit crawl size

```bash
python main.py https://example.com --max-pages 20
```

### JavaScript-rendered websites

```bash
python main.py https://example.com --dynamic
```

### Custom output folder

```bash
python main.py https://example.com --output ./clone
```

**Output example:**

```text
output/
└── example.com/
    ├── index.html              # Starting page
    ├── about.html              # Additional page, if selected
    ├── styles.css              # Combined styles; fonts embedded
    └── images/                 # Images used by the pages and stylesheet
```

### View the generated site

HTML is opened in a web browser; it is not run as Python code. In VS Code,
right-click `output/example.com/index.html` and choose **Open with Live Server**
(install the Live Server extension if that option is missing). On macOS, you can
also open it from the terminal with:

```bash
open output/example.com/index.html
```

Clones are static snapshots. Cookies, sign-in, forms, and other features that
depend on the original site's server are not carried over or expected to work.
Images are saved in `images/` and fonts are embedded in the CSS. JavaScript files
are not copied; use `--dynamic` to save the page after its client-side content has rendered.
Some sites may still be incomplete when they require sign-in, block automated
requests, load content only after scrolling or user interaction, or rely on
server APIs. Dynamic rendering captures the visible page but does not bypass
access controls or recreate backend functionality.

---

## Features
-	Full Site Crawling — Automatically discovers all internal pages
-	Compact Output — One HTML file per selected page and one shared stylesheet
-	Offline Navigation — Links rewritten for local browsing
-	Organised Assets — Images share an images/ folder; fonts are embedded
-	Dynamic Rendering — Playwright support for modern JS apps

---

## Screenshots

<p align="center">
  <img src="public/screenshot-1.png" alt="WebCloner Screenshot 1" width="800" />
</p>

---

## Data & Privacy

WebCloner downloads only publicly accessible content and does not bypass authentication, paywalls, or private systems.

> [!NOTE]
> Forms are disabled, authentication endpoints removed, and JavaScript is omitted from the static snapshot.

> [!CAUTION]
> This project is provided strictly for educational purposes.
> Real website cloning or misuse may violate laws or website terms.
> The author does not take responsibility for improper use.

---

<h3 align="center">
WebCloner does not accept feature implementations via pull requests. Feature requests and bug reports are welcome via GitHub Issues.
</h3>

---

<p align="center">
  © 2026 Niko Marinović. All rights reserved.
</p>
