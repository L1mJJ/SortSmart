# SortSmart

## Backend setup

Use Python 3.13 from the repository root. Create a virtual environment and install the pinned backend dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
python -m uvicorn backend.app.main:app --reload
```

On macOS or Linux, run the following from the repository root.

```sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
cp .env.example .env
python -m uvicorn backend.app.main:app --reload
```

Copy the example only when creating a new local configuration. It explicitly enables the mock classifier and leaves the frontend allowlist empty. The backend reads `.env` from the repository root regardless of the working directory. Process environment values take precedence, including empty values. For example, set `$env:SORTSMART_CLASSIFIER = 'mock'` in PowerShell or `export SORTSMART_CLASSIFIER=mock` in a POSIX shell to enable the mock without a file. Restart the backend after changing configuration.

| Variable | Behavior |
| --- | --- |
| `SORTSMART_CLASSIFIER` | Set to `mock` to enable the development fixture. A valid classification upload returns `503` when the setting is missing, empty, or unsupported. |
| `SORTSMART_ALLOWED_ORIGINS` | Optional comma-separated HTTP or HTTPS origins. Spaces around entries, empty entries, and duplicates are ignored. Each origin must contain a host and may contain a port. Wildcards, paths (including trailing slashes), queries, fragments, and user information cause startup to fail. An empty list grants no cross-origin access. |
| `GEMINI_API_KEY` | Reserved for the future Member 4 adapter. Stage 11B does not read or use it. |

The local API base URL is `http://127.0.0.1:8000` and its same-origin Swagger UI is at `http://127.0.0.1:8000/docs`. Git ignores the real `.env` and allows the `.env.example` template to be shared.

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

To verify locally, open Swagger UI and submit a valid JPEG, PNG, or WebP to `POST /api/classify`. With mock mode enabled, expect `200` and `X-SortSmart-Classifier: mock`. To check CORS, add `http://localhost:5173` as a temporary example origin and restart. Run the following with `curl` on macOS/Linux or `curl.exe` on Windows.

```sh
curl -i -X OPTIONS http://127.0.0.1:8000/api/classify -H "Origin: http://localhost:5173" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type"
curl -i http://127.0.0.1:8000/api/classify -H "Origin: http://localhost:5173" -F "image=@sample.png"
```

Expect `200` and `Access-Control-Allow-Origin: http://localhost:5173` on both responses. The upload should also expose `X-SortSmart-Classifier`. Repeat the preflight with an unlisted origin and expect `400` without `Access-Control-Allow-Origin`. With an empty allowlist, the API grants no cross-origin access and the preflight receives the route's normal `405`.

## Gemini provider handover (Member 4)

- Implement the synchronous `classify(self, image_bytes: bytes, media_type: str) -> object` method and a stable `name` string suitable for the `X-SortSmart-Classifier` response header. The backend passes the original validated bytes and normalized `image/jpeg`, `image/png`, or `image/webp` media type.
- Return a candidate with `item`, `category`, `explanation`, and `uncertain`. `ClassificationResult` requires nonempty strings for the item and explanation, one of the six category identifiers above, and a strict boolean for uncertainty. Set `uncertain` when the image or result is ambiguous so the backend can select general guidance.
- Add an explicit provider selection through `SORTSMART_CLASSIFIER` when the adapter is implemented. The template reserves `GEMINI_API_KEY` for that integration. Supply real credentials through a server-side environment variable or deployment secret store. Keep them out of the repository, frontend, logs, and API responses.
- Bound the provider call with an explicit request timeout. If retries are used, cap them within the overall request budget. A synchronous provider call occupies a worker thread while waiting. Initialize a reusable client per process if the SDK supports concurrent use, and close it during application shutdown. Account for SDK thread-safety and surface initialization or configuration failures as provider unavailability.
- Raise `ClassifierUnavailable` for timeouts, transport failures, credential rejection, rate limits, or service unavailability. The endpoint returns `503`. Raise `InvalidClassificationResponse` when a completed response cannot be parsed into a candidate, or let schema validation reject a malformed candidate. Both return `502`. The client receives fixed error details for both statuses.

## Tests and known limitations

Run the backend suite and check the environment from the repository root with the virtual environment active. On Windows, a fresh temporary directory for each full run avoids the known permissions issue with reused pytest directories.

```powershell
$testTemp = ".venv/pytest-temp-$([guid]::NewGuid().ToString('N'))"
python -m pytest backend/tests -v --basetemp="$testTemp" -p no:cacheprovider
python -m pip check
```

On other systems, run `python -m pytest backend/tests -v` and `python -m pip check`.

- The 5 MiB limit applies to the image after multipart parsing. Larger requests or extra parts can still consume network bandwidth and parser memory or temporary storage before the route runs. For deployment, evaluate a total request-body limit at the ingress with room for multipart overhead, along with upload timeouts and resource limits suitable for the host.
- The initial Malaysian recycling guidance and its sources were reviewed on **2 December 2026** and documented in `backend/data/recycling_guidance.json`. The guidance draws on provider-specific preparation and acceptance information. Confirm acceptance and handling with the local provider because these vary by item and collection programme. For example, IPC accepts certain food and beverage glass bottles and jars, while SELKitar excludes glass. Final group review with Member 5 remains outstanding before publication. [SELKitar preparation guidance](https://www.selkitar.com.my/en), [SELKitar accepted and excluded items](https://www.selkitar.com.my/en/barangan-kitar-semula), [IPC Recycling & Buy-Back Centre terms](https://www.ipc.com.my/services/recycling-buy-back-center/termsconditions/).
- The Department of Environment Malaysia references were reviewed using indexed excerpts because direct retrieval was unavailable. Its household e-waste guidance supports using registered or authorized collectors. The scheduled waste guidelines provide background for specialized handling. Ask the local authority which dedicated service can handle a specific hazardous household item. [Household e-waste collection](https://ewaste.doe.gov.my/about/where-can-i-discharge-recycle-e-waste/), [Scheduled waste guidelines](https://www.doe.gov.my/en/scheduled-waste-guidelines/).
- The pinned FastAPI `0.165.0`, Starlette `1.10.0`, and HTTPX `0.29.0` pass `pip check`. Starlette warns that its `TestClient` fallback to HTTPX is deprecated and points to `httpx2`. This is a non-blocking test maintenance issue for a separate compatibility evaluation.
