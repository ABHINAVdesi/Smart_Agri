# Smart Agriculture Assistant

Smart Agriculture Assistant helps farmers check leaf images for possible crop health issues. The supplied model covers Tomato, Potato, and Maize. Create an account, upload a photo, and review the model result, confidence threshold, and general crop-care guidance. The app keeps the supplied botanical visual style under the official hackathon name.

## Architecture

- **Frontend:** React + Vite. It provides registration/sign-in, protected upload, scan results, and paginated history.
- **API:** FastAPI validates requests, handles Argon2 password hashes and database-backed sessions, sanitizes uploads, and calls `backend/app/ml/predict.py`.
- **Data:** SQLite by default; set `DATABASE_URL` to use PostgreSQL. Scan records belong to the account that created them.
- **Files:** Sanitized images are stored privately under `backend/storage/uploads` and removed when their scan is deleted.
- **Model:** `ml/model.keras` loads once at API startup with safe deserialization. The color-pattern estimate is only used if the model file is removed. See [model integration](ml/README.md).
- **Optional deployment:** Docker Compose runs PostgreSQL, the API, and Nginx on one origin. See [DEPLOYMENT.md](DEPLOYMENT.md).

## Project layout

```text
backend/
  app/                 FastAPI routes, auth, database, upload, prediction adapter
  requirements.txt     Local API dependencies
  requirements-ml.txt  TensorFlow inference dependency
  requirements-postgres.txt  Optional PostgreSQL driver
frontend/
  src/                 React app, API client, and styles
  Dockerfile           Production frontend build
  nginx.conf           Static hosting, security headers, and /api proxy
ml/
  class_names.json     Class order for your trained model
  recommendations.json Crop-care guidance for model classes
  confidence_threshold.json  Low-confidence review threshold
  README.md            Model setup and preprocessing requirements
docker-compose.yml     Optional local PostgreSQL + API + frontend
setup.ps1              One-time Windows dependency setup
run-local.ps1           Start the API and web app
stop-local.ps1          Stop local app processes
SECURITY.md            Security review and deployment checklist
DEPLOYMENT.md          Optional Render, Railway, and Vercel notes
UI-REVIEW.md            Comparison with the two supplied design references
```

## Run on Windows

From the project folder in PowerShell, install once and then start the app:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
powershell -ExecutionPolicy Bypass -File .\run-local.ps1
```

The setup script installs Python 3.11 dependencies, TensorFlow, and locked npm packages. TensorFlow is a large first download and requires internet access. The run script opens <http://127.0.0.1:5173>, starts the API and Vite in hidden windows, and saves logs in `.runtime`. Stop both with `powershell -ExecutionPolicy Bypass -File .\stop-local.ps1`. The API health endpoint is <http://127.0.0.1:8000/api/health>.

## PostgreSQL option

Install the additional driver with `pip install -r backend\requirements-postgres.txt`, then set `DATABASE_URL` in `backend\.env` to a PostgreSQL URL. SQLite remains the default for the local demo.

## Optional Docker run

Docker Compose starts PostgreSQL, the API, and a static frontend behind one local address. Copy `.env.docker.example` to `.env.docker`, set a private database password, then run:

```powershell
docker compose --env-file .env.docker up --build
```

Open <http://localhost:8080>. Uploaded images and the PostgreSQL database use named volumes. The local Compose cookie setting is HTTP-only; set `AUTH_COOKIE_SECURE=true` behind HTTPS in a hosted environment. See [DEPLOYMENT.md](DEPLOYMENT.md) for hosting notes.

## Image uploads

Uploads accept JPG, PNG, and WebP files up to 5 MB. The API checks the extension and decoded image format, rejects oversized or animated images, limits image dimensions, and re-encodes each photo to JPEG to remove embedded metadata. Images use generated filenames in the private `backend/storage/uploads` folder, with ownership and scan metadata in the database. Authenticated users can retrieve or delete only their own scan image through the API.

## Predictions and model files

This project includes your supplied trained model and class/recommendation files. The API loads it once at startup using safe deserialization, validates its RGB input, output count, class list, and confidence threshold, and uses the matching crop-care advice. The model contains its own input rescaling layer, so the adapter passes RGB pixels in the 0–255 range. Scores below the configured 70% threshold are labeled uncertain. If you remove the model, the app falls back to the clearly labeled demo estimate. See [the model integration notes](ml/README.md).

## Authentication security

- Passwords are hashed with Argon2; raw passwords are never persisted.
- The browser receives an HttpOnly session cookie. Only a SHA-256 digest of the random session token is stored in the database.
- Session records expire after 12 hours and are deleted on logout.
- State-changing auth endpoints validate the request origin and a CSRF token.
- Signup and login are rate-limited per process. Multi-server deployments need a shared limiter such as Redis.
- Set `AUTH_COOKIE_SECURE=true` behind HTTPS for deployment.
- Email verification is not enabled yet; the user table includes `is_email_verified` as a future extension point.

For deployment checks, use [the security checklist](SECURITY.md). Never use the demo estimate as a diagnosis or treatment instruction.

## Manual smoke check

After starting both servers, verify the following in a browser:

1. Create an account, sign out, and sign back in.
2. Upload one JPG, PNG, or WebP leaf photo under 5 MB for each supported crop.
3. Confirm the result is labeled **Model result** and that recommendation advice matches its class; a score below 70% must display an uncertainty warning.
4. Open scan history, confirm the image and result appear, and delete a scan to confirm its image is removed.
5. Sign out and confirm the private workspace returns to the login screen.

Try an unsupported file type or an image over 5 MB to confirm the upload is rejected.

## Future improvements

- Validate the model's field performance and advice with crop specialists and regional field images.
- Add automated API and browser regression tests, including cross-account access and malicious upload cases.
- Move rate limits to Redis and uploads to private S3-compatible object storage before adding replicas.
- Add database migrations, backup and retention policies, monitoring, and operational alerts.
- Add email verification, password reset, and optional multi-factor authentication.
- Add offline-friendly mobile support and a multilingual interface for local growers.

## Optional result tools

The result screen can read advice aloud using the browser's English speech voice. **Save report as PDF** opens the print dialog; choose **Save as PDF** as the printer/destination. The printed report hides navigation and uses a white page for legibility.

## Current phase

The supplied classifier is integrated. A model score is not a diagnosis; confirm crop symptoms and treatment choices with a local agriculture adviser.
