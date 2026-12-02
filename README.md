# SortSmart

## Backend setup

Use Python 3.13 from the repository root. Create a virtual environment and install the pinned backend dependencies.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
$env:SORTSMART_CLASSIFIER = 'mock'
python -m uvicorn backend.app.main:app --reload
```

On macOS or Linux, activate with `source .venv/bin/activate` and set `export SORTSMART_CLASSIFIER=mock` before starting Uvicorn. The local API base URL is `http://127.0.0.1:8000` and Swagger UI is at `http://127.0.0.1:8000/docs`.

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
    "preparation": ["Empty the container.", "Clean and remove excess residue."],
    "disposal": "Check whether the plastic type is accepted by local recycling collectors."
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

For a separately hosted React frontend, confirm its exact scheme, host, and port for each environment before configuring FastAPI CORS. Allow only those origins, the API methods and request headers the frontend uses, and expose `X-SortSmart-Classifier` if browser code needs to read it. CORS configuration is pending the actual frontend origin.

## Gemini provider handover (Member 4)

- Implement the synchronous `classify(self, image_bytes: bytes, media_type: str) -> object` method and a stable `name` string suitable for the `X-SortSmart-Classifier` response header. The backend passes the original validated bytes and normalized `image/jpeg`, `image/png`, or `image/webp` media type.
- Return a candidate with `item`, `category`, `explanation`, and `uncertain`. `ClassificationResult` requires nonempty strings for the item and explanation, one of the six category identifiers above, and a strict boolean for uncertainty. Set `uncertain` when the image or result is ambiguous so the backend can select general guidance.
- Add an explicit provider selection through `SORTSMART_CLASSIFIER` when the adapter is implemented. Obtain the API key from a server-side environment variable or deployment secret store. Keep it out of the repository, frontend, logs, and API responses.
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
- Recycling guidance and its source fields are provisional. Member 5 still needs to verify the sources and local guidance before publication.
- The pinned FastAPI `0.165.0`, Starlette `1.10.0`, and HTTPX `0.29.0` pass `pip check`. Starlette warns that its `TestClient` fallback to HTTPX is deprecated and points to `httpx2`. This is a non-blocking test maintenance issue for a separate compatibility evaluation.
