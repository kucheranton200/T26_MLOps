# syntax=docker/dockerfile:1.7

FROM python:3.12-slim AS quality

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --upgrade pip && pip install ".[dev,tracking]"

COPY tests ./tests
COPY scripts ./scripts
COPY data ./data
COPY students ./students
COPY .github/workflows/ci.yml ./.github/workflows/ci.yml

RUN mkdir -p students/reports students/data/processed students/data/split students/models

RUN ruff check src tests scripts

RUN python -m mlops_project.validate_data \
        --data     data/students_sample.csv \
        --contract data/students_contract.json \
        --report   students/reports/validation.json

RUN python -m mlops_project.students.preprocess --config students/params.yaml

RUN python -m mlops_project.students.split_data --config students/params.yaml

ARG TRAIN_CONFIG=students/params.yaml
RUN python -m mlops_project.students.train --config "${TRAIN_CONFIG}"

RUN python -m pytest -q


FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MODEL_PATH=/app/models/model.skops

WORKDIR /app

RUN groupadd --system --gid 10001 app \
 && useradd  --system --uid 10001 --gid 10001 \
        --no-create-home --home-dir /app --shell /usr/sbin/nologin app

COPY pyproject.toml README.md /tmp/meta/
RUN mkdir -p /tmp/meta/src/mlops_project \
 && : > /tmp/meta/src/mlops_project/__init__.py \
 && pip install --upgrade pip \
 && pip install /tmp/meta \
 && rm -rf /tmp/meta

RUN rm -rf /usr/local/lib/python3.12/site-packages/mlops_project \
           /usr/local/lib/python3.12/site-packages/mlops_team2_project-*.dist-info
COPY --from=quality /usr/local/lib/python3.12/site-packages/mlops_project \
                    /usr/local/lib/python3.12/site-packages/mlops_project
COPY --from=quality /usr/local/lib/python3.12/site-packages/mlops_team2_project-*.dist-info \
                    /usr/local/lib/python3.12/site-packages/

COPY --from=quality --chown=10001:10001 \
     /build/students/models/model.skops /app/models/model.skops
COPY --from=quality /build/data/students_contract.json /app/data/students_contract.json
COPY --from=quality /build/students/params.yaml /app/students/params.yaml

USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import sys,urllib.request; r=urllib.request.urlopen('http://127.0.0.1:8080/readyz',timeout=3); sys.exit(0 if r.status==200 else 1)"

CMD ["python", "-m", "mlops_project.students.serve"]
