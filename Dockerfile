# The spend planner in one container: the API and the dashboard, at the same address.
#
#   docker compose up --build        then open http://localhost:8000
#
# The model is already trained. The image holds only the small response file (0.4 MB), so PyMC is not needed.

# 1. Next.js builds the dashboard into plain files. Node.js is used only here and is not in the final image.
FROM node:24-slim AS site
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /site
COPY dashboard/package.json dashboard/package-lock.json ./
RUN npm ci
COPY dashboard/ ./
RUN npm run build

# 2. Python serves the API and the built dashboard.
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
WORKDIR /app

# packages first: they change less often than the code, so the next build is faster
COPY api/requirements.txt api/constraints.txt api/
RUN pip install --no-cache-dir -r api/requirements.txt -c api/constraints.txt

COPY src/planner/planner.py src/planner/response.py src/planner/
COPY src/mlops/registry.py src/mlops/
COPY models/response_aquaveil_india.npz models/registry.json models/
COPY docs/model/accuracy.csv docs/model/backtest_summary.csv docs/model/holdout_forecast.csv docs/model/
COPY docs/mlops/monitoring.json docs/mlops/pipeline_run.json docs/mlops/
COPY api/ api/
COPY --from=site /site/out/ dashboard/out/

# the build fails here if the model file is not the one in the registry
RUN python -c "import sys; sys.path[:0] = ['src/mlops']; import registry; print('model', registry.verify(registry.MODELS / registry.SMALL)['version'])"

# the app does not run as administrator
RUN useradd --create-home --uid 1000 aquaveil
USER aquaveil

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD ["python", "-c", "import os, urllib.request as u; u.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)"]

# hosting services choose the port with PORT, and tell with a header that the visitor uses https
CMD ["sh", "-c", "exec python -m uvicorn api.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
