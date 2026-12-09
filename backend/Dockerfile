ARG SHOPORA_IMAGE_PROFILE=runtime
FROM node:22-bookworm AS promptfoo
RUN npm install -g promptfoo@0.125.1 --no-audit --no-fund
FROM python:3.12-slim-bookworm AS runtime
WORKDIR /app
COPY backend/requirements.txt backend/requirements-eval.txt ./
RUN apt-get update && apt-get install -y --no-install-recommends chromium fonts-liberation ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=promptfoo /usr/local/bin/node /usr/local/bin/node
COPY --from=promptfoo /usr/local/lib/node_modules /usr/local/lib/node_modules
# Use the package's actual declared executable rather than assuming its location.
RUN rm -f /usr/local/bin/promptfoo && node -e 'const fs=require("fs"),p="/usr/local/lib/node_modules/promptfoo/",b=require(p+"package.json").bin;fs.symlinkSync(p+(typeof b==="string"?b:b.promptfoo),"/usr/local/bin/promptfoo")'
RUN pip install --no-cache-dir -r requirements.txt -r requirements-eval.txt && useradd -m shopora && mkdir /data && chown shopora /data
ENV DEEPEVAL_TELEMETRY_OPT_OUT=YES RAGAS_DO_NOT_TRACK=true PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1
COPY backend/report_center.py backend/customer_products.py backend/account_center.py backend/account_security.py backend/cloud_storage.py backend/commerce_v2.py backend/returns_v21.py backend/commerce_notices.py backend/refund_agent.py backend/refund_policy.py backend/returns_v1.py backend/evaluation_queue.py backend/evaluation_cases.json backend/retrieval.py backend/main.py backend/gemini_v5.py backend/quality_v3.py backend/browser_v4.py backend/pytest_v4.py backend/evaluation_v6.py .
COPY backend/offline_tests ./offline_tests
USER shopora
CMD ["sh","-c","exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]

FROM python:3.12-slim-bookworm AS lite
WORKDIR /app
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && useradd -m shopora
COPY backend/report_center.py backend/customer_products.py backend/account_center.py backend/account_security.py backend/cloud_storage.py backend/commerce_v2.py backend/returns_v21.py backend/commerce_notices.py backend/refund_agent.py backend/refund_policy.py backend/returns_v1.py backend/evaluation_queue.py backend/evaluation_cases.json backend/retrieval.py backend/main.py backend/gemini_v5.py backend/quality_v3.py backend/browser_v4.py backend/pytest_v4.py backend/evaluation_v6.py ./
ENV SHOPORA_LIMITED_EVAL=1
USER shopora
CMD ["sh","-c","exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]

FROM ${SHOPORA_IMAGE_PROFILE} AS cloud
COPY frontend/index.html frontend/fallback.svg /app/storefront/
COPY frontend/assets /app/storefront/assets
ENV SHOPORA_CLOUD=1 SHOPORA_STOREFRONT_DIR=/app/storefront
