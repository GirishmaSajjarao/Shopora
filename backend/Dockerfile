FROM node:22-bookworm AS promptfoo
RUN npm install -g promptfoo@0.125.1 --no-audit --no-fund
FROM python:3.12-slim-bookworm
WORKDIR /app
COPY requirements.txt requirements-eval.txt ./
RUN apt-get update && apt-get install -y --no-install-recommends chromium fonts-liberation ca-certificates && rm -rf /var/lib/apt/lists/*
COPY --from=promptfoo /usr/local/bin/node /usr/local/bin/node
COPY --from=promptfoo /usr/local/lib/node_modules /usr/local/lib/node_modules
# Use the package's actual declared executable rather than assuming its location.
RUN rm -f /usr/local/bin/promptfoo && node -e 'const fs=require("fs"),p="/usr/local/lib/node_modules/promptfoo/",b=require(p+"package.json").bin;fs.symlinkSync(p+(typeof b==="string"?b:b.promptfoo),"/usr/local/bin/promptfoo")'
RUN pip install --no-cache-dir -r requirements.txt -r requirements-eval.txt && useradd -m shopora && mkdir /data && chown shopora /data
ENV DEEPEVAL_TELEMETRY_OPT_OUT=YES RAGAS_DO_NOT_TRACK=true PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1
COPY retrieval.py main.py gemini_v5.py quality_v3.py browser_v4.py pytest_v4.py evaluation_v6.py .
COPY offline_tests ./offline_tests
USER shopora
CMD ["sh","-c","exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
