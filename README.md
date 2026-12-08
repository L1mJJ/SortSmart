# SortSmart

## Run SortSmart locally

Install Git and Python 3.13. Use two terminals, one for the FastAPI backend and one for the frontend. Run the following commands in order and resolve any command errors before continuing.

### 1. Clone and install the backend

In Windows PowerShell, use the virtual environment's Python directly. This requires no activation or PowerShell execution policy changes.

```powershell
git clone --branch integration/full-system https://github.com/L1mJJ/SortSmart.git
Set-Location SortSmart
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

If the Windows Python launcher (`py`) is unavailable, check that `python --version` reports Python 3.13, then use `python -m venv .venv`.

On macOS or Linux, use a terminal with a POSIX-compatible shell such as Bash or Zsh.

```sh
git clone --branch integration/full-system https://github.com/L1mJJ/SortSmart.git
cd SortSmart
python3.13 -m venv .venv
./.venv/bin/python -m pip install -r backend/requirements.txt
if [ ! -e .env ] && [ ! -L .env ]; then
  cp .env.example .env
fi
```

### 2. Configure mock mode and start FastAPI

Open the repository-root `.env` in a text editor. The copy commands preserve an existing file. Set or update these two entries, keeping any other settings you need.

```dotenv
SORTSMART_CLASSIFIER=mock
SORTSMART_ALLOWED_ORIGINS=http://127.0.0.1:5500
```

The template selects mock mode and starts with an empty origin allowlist. The browser needs the exact origin above, with no trailing slash. The backend reads the repository-root `.env` and gives inherited process environment variables precedence over it, even when a process variable is empty. If you want the file to control the settings, clear conflicting overrides in the terminal that launches the backend. In PowerShell, use `Remove-Item Env:SORTSMART_CLASSIFIER, Env:SORTSMART_ALLOWED_ORIGINS -ErrorAction SilentlyContinue`. In a POSIX shell, use `unset SORTSMART_CLASSIFIER SORTSMART_ALLOWED_ORIGINS`. The same precedence applies to `GEMINI_API_KEY`.

For Gemini mode, use `SORTSMART_CLASSIFIER=gemini` and configure a valid `GEMINI_API_KEY` privately in the ignored local `.env`, the backend process environment, or a deployment secret store. Keep the key out of Git, frontend code, terminal command history, and shared output. After any classifier, key, or CORS change, stop FastAPI with Ctrl+C and start it again from the terminal with the intended settings.

| Variable | Behavior |
| --- | --- |
| `SORTSMART_CLASSIFIER` | Explicitly set `mock` for the fixed development fixture or `gemini` for Gemini image classification. A valid image upload returns `503` when the setting is missing, empty, or unsupported. |
| `SORTSMART_ALLOWED_ORIGINS` | Optional comma-separated HTTP or HTTPS origins. Spaces around entries, empty entries, and duplicates are ignored. Each origin must contain a host and may contain a port. Wildcards, paths (including trailing slashes), queries, fragments, and user information cause startup to fail. An empty list grants no cross-origin access. |
| `GEMINI_API_KEY` | Required in Gemini mode. A missing or blank key causes valid image uploads to return `503`. Mock mode requires no key. Keep real keys out of Git, frontend code, and logs. |

Start FastAPI from the repository root and leave it running.

Windows PowerShell

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

macOS or Linux

```sh
./.venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/api/health` to check that FastAPI is responding. Swagger UI is at `http://127.0.0.1:8000/docs`.

### 3. Serve the frontend from a temporary directory

In a second terminal, go to the root of your SortSmart clone. Create a fresh directory in your system temporary area and copy the public `SortSmart.html` into it. The page currently needs only this local file. Serve only that directory so the repository, `.git`, backend files, virtual environment, and `.env` credentials stay outside the web server's document root. If the frontend later needs local assets, copy only the public assets it references.

Windows PowerShell

```powershell
$frontendDir = Join-Path ([System.IO.Path]::GetTempPath()) ("sortsmart-frontend-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $frontendDir -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath SortSmart.html -Destination $frontendDir -ErrorAction Stop
.\.venv\Scripts\python.exe -m http.server 5500 --bind 127.0.0.1 --directory "$frontendDir"
```

macOS or Linux

```sh
frontend_dir=$(mktemp -d /tmp/sortsmart-frontend.XXXXXXXX) &&
  cp SortSmart.html "$frontend_dir/" &&
  ./.venv/bin/python -m http.server 5500 --bind 127.0.0.1 --directory "$frontend_dir"
```

Open `http://127.0.0.1:5500/SortSmart.html` in your browser. The page loads React, ReactDOM, and Babel from external CDN libraries and needs internet access when those libraries are uncached. It requires neither `npm install` nor `npm run build`.

Upload a valid JPEG, PNG, or WebP. In mock mode, every valid image should display the same **Plastic beverage bottle** result, the **plastic** category, and plastic recycling guidance. Mock mode uses a fixed fixture and performs no image recognition. When finished, press Ctrl+C in each server terminal. You can then delete the temporary frontend directory.

### Troubleshooting

- If a server reports that its address is already in use, stop the process using that port or close an earlier SortSmart server. The frontend calls port `8000` and this setup allows the frontend origin on port `5500`.
- If the page is blank, check the browser console and network panel for blocked or failed CDN downloads. If the page returns `404`, check that `SortSmart.html` was copied into the directory passed to `--directory`.
- If classification fails in the browser, check the API health URL and confirm that the browser opened the exact `http://127.0.0.1:5500` origin. Opening the HTML directly or using `localhost` gives a different origin. Check the allowlist and environment overrides, then restart FastAPI.
- If a valid upload returns `503`, check that the running backend has `mock` selected for the local smoke test. In Gemini mode, check the server-side key configuration and provider availability without sharing the key.

## API and frontend handover (Member 2)

- `GET /api/health` returns `200` with `{"status":"ok","service":"SortSmart API"}`. This checks that the API is running. Use a classification request to check the provider and guidance flow.
- `POST /api/classify` accepts `multipart/form-data` with a required file field named `image`. In a browser, append the file to `FormData` under `image` and let the browser set `Content-Type` with its multipart boundary.
- Accepted formats are JPEG (`image/jpeg`), PNG (`image/png`), and WebP (`image/webp`). The declared media type must match the file contents. Each image can be up to 5 MiB (5,242,880 bytes) with positive dimensions and at most 25 million total pixels.
- Categories are `plastic`, `paper`, `cardboard`, `glass`, `metal`, and `general_waste`.

A successful mock request returns `200` with `X-SortSmart-Classifier: mock` and the following body. Mock mode returns the same development fixture for every valid image and performs no image recognition.

```json
{
  "success": true,
  "result": {
    "item": "Plastic beverage bottle",
    "category": "plastic",
    "explanation": "Mock classification result for development testing only.",
    "uncertain": false
  },
  "guidance": {
    "preparation": ["Empty the container.", "Remove residue, then clean and dry the container where appropriate."],
    "disposal": "Confirm that your local recycling collector accepts the plastic type and item before putting it out or dropping it off."
  }
}
```

When `result.uncertain` is `true`, show the uncertainty and use the returned guidance. The backend preserves the classification result and supplies conservative general guidance to help the user verify the item and its disposal options.

| HTTP status | Meaning |
| --- | --- |
| `400` | Empty, corrupted, or otherwise invalid image |
| `413` | Image exceeds 5 MiB |
| `415` | Unsupported or mismatched image media type |
| `422` | Missing `image` field or FastAPI request validation failure |
| `500` | Internal failure, including upload read or close failure or unavailable guidance |
| `502` | Invalid classification provider response |
| `503` | Classification provider unavailable or unconfigured |

Application errors have a string `detail`, for example `{"detail":"Uploaded file is empty"}`. FastAPI validation errors have an array of issue objects. Use the HTTP status to select the UI state and handle both shapes. A missing image produces a response like this one.

```json
{
  "detail": [
    {"type": "missing", "loc": ["body", "image"], "msg": "Field required", "input": null}
  ]
}
```

For a separately hosted frontend, confirm its exact scheme, host, and port for each environment with Member 2. For example, `SORTSMART_ALLOWED_ORIGINS=http://localhost:5173,https://frontend.example` illustrates a development origin and a hosted origin. Port `5173` is an example. `localhost` and `127.0.0.1` are distinct origins.

For allowed origins, CORS permits `GET` and `POST`, allows `Content-Type` for uploads alongside standard CORS-safelisted headers, and exposes `X-SortSmart-Classifier`. Credentialed CORS is disabled. CORS governs which browser scripts can read cross-origin responses. Use separate authentication and network controls where access restrictions are required. Requests from command-line clients can still reach the API.

To verify locally, open Swagger UI and submit a valid JPEG, PNG, or WebP to `POST /api/classify`. With mock mode enabled, expect `200` and `X-SortSmart-Classifier: mock`. To check CORS with the local frontend configuration above, run the following with `curl` on macOS/Linux or substitute `curl.exe` on Windows. Replace `sample.png` with the path to a valid PNG.

```sh
curl -i -X OPTIONS http://127.0.0.1:8000/api/classify -H "Origin: http://127.0.0.1:5500" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type"
curl -i http://127.0.0.1:8000/api/classify -H "Origin: http://127.0.0.1:5500" -F "image=@sample.png"
```

Expect `200` and `Access-Control-Allow-Origin: http://127.0.0.1:5500` on both responses. The upload should also expose `X-SortSmart-Classifier`. Repeat the preflight with an unlisted origin and expect `400` without `Access-Control-Allow-Origin`. With an empty allowlist, the API grants no cross-origin access and the preflight receives the route's normal `405`.

## Gemini provider (Member 4)

Live Gemini classification remains pending verification by Member 4, who owns the Gemini integration.

- The backend uses `google-genai==3.8.0`, installed through `backend/requirements.txt`, to send validated images to `gemini-2.5-flash`. Successful requests include `X-SortSmart-Classifier: gemini`.
- Gemini uses the shared `ClassificationResult` schema for structured output. The backend selects local guidance for the returned category, with general guidance when the result is uncertain.
- Gemini requests are synchronous and use a 15-second timeout setting with up to one adapter retry. Provider request failures return `503` and invalid structured responses return `502`.
- To verify Gemini manually, configure a valid server-side key, restart, and submit a non-sensitive image of a cardboard box through Swagger UI. Check the provider header, category, and matching guidance. To verify missing-key handling, set `GEMINI_API_KEY` to an empty value, restart with Gemini still selected, and expect `503` for a valid image.

## Tests and known limitations

The frontend and backend were integrated and manually tested in mock mode. A fresh backend dependency installation was verified, and all 149 backend automated tests passed.

Run the backend suite and check the environment from the repository root. On Windows, give each run a fresh pytest temporary directory to avoid the known permissions issue with reused directories.

```powershell
$testTemp = ".venv/pytest-temp-$([guid]::NewGuid().ToString('N'))"
.\.venv\Scripts\python.exe -m pytest backend/tests -v --basetemp="$testTemp" -p no:cacheprovider
.\.venv\Scripts\python.exe -m pip check
```

On macOS or Linux, run `./.venv/bin/python -m pytest backend/tests -v` and `./.venv/bin/python -m pip check`.

Automated Gemini tests simulate SDK responses and failures. They require no API key and make no live Gemini requests.

- The 5 MiB limit applies to the image after multipart parsing. Larger requests or extra parts can still consume network bandwidth and parser memory or temporary storage before the route runs. For deployment, evaluate a total request-body limit at the ingress with room for multipart overhead, along with upload timeouts and resource limits suitable for the host.
- The initial Malaysian recycling guidance and its sources were reviewed on **2 December 2026** and documented in `backend/data/recycling_guidance.json`. The guidance draws on provider-specific preparation and acceptance information. Confirm acceptance and handling with the local provider because these vary by item and collection programme. For example, IPC accepts certain food and beverage glass bottles and jars, while SELKitar excludes glass. Final group review with Member 5 remains outstanding before publication. [SELKitar preparation guidance](https://www.selkitar.com.my/en), [SELKitar accepted and excluded items](https://www.selkitar.com.my/en/barangan-kitar-semula), [IPC Recycling & Buy-Back Centre terms](https://www.ipc.com.my/services/recycling-buy-back-center/termsconditions/).
- The Department of Environment Malaysia references were reviewed using indexed excerpts because direct retrieval was unavailable. Its household e-waste guidance supports using registered or authorized collectors. The scheduled waste guidelines provide background for specialized handling. Ask the local authority which dedicated service can handle a specific hazardous household item. [Household e-waste collection](https://ewaste.doe.gov.my/about/where-can-i-discharge-recycle-e-waste/), [Scheduled waste guidelines](https://www.doe.gov.my/en/scheduled-waste-guidelines/).
- The pinned FastAPI `0.165.0`, Starlette `1.10.0`, and HTTPX `0.29.0` pass `pip check`. Starlette warns that its `TestClient` fallback to HTTPX is deprecated and points to `httpx2`. This is a non-blocking test maintenance issue for a separate compatibility evaluation.
