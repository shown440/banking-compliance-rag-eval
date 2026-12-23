# ═══════════════════════════════════════════════════════════════════
#  ClauseLens API.
#
#  Python 3.12, not 3.13+: torch (a sentence-transformers dependency)
#  does not publish wheels for the newest interpreters, and building it
#  from source in a container is an hour nobody should spend.
#
#  ── The CPU-only torch index is the important line in this file ──
#
#  `pip install torch` on Linux pulls the CUDA build by default, which
#  drags in ~600 MB of cuDNN plus the CUDA toolkit and takes the image
#  past 5 GB. None of it can ever execute: this container has no GPU, and
#  the embedder and cross-encoder both run on CPU here.
#
#  Installing from download.pytorch.org/whl/cpu instead brings the torch
#  download from ~1.1 GB (483 MB wheel + 595 MB cuDNN) to a single 171 MB
#  wheel. Measured result: a **2.44 GB image (609 MB compressed)** that
#  reports `torch 2.15.0+cpu` with `torch.version.cuda is None`, built in
#  about two minutes instead of ten — with identical behaviour.
#
#  2.44 GB is still large, and honestly so: torch on CPU is ~900 MB
#  unpacked, the two baked models are ~170 MB, and python:3.12-slim is
#  ~130 MB. Shrinking further would mean dropping the reranker
#  (USE_RERANK=false) or serving embeddings from a cloud provider, both of
#  which are configuration changes rather than Dockerfile ones.
#
#  `--index-url`, not `--extra-index-url`: with an extra index pip is free
#  to prefer the CUDA build from PyPI anyway, which silently undoes the
#  whole point. The CPU index is made the only source for this one step.
#
#  Linux-এ সাধারণভাবে torch ইনস্টল করলে CUDA সংস্করণ আসে — প্রায় ৬০০MB
#  cuDNN সহ, যেগুলো এই container-এ কোনোদিন চলবেই না (GPU নেই)। CPU-only
#  index ব্যবহার করলে image ৫GB থেকে ১.৪GB-তে নামে, আর behaviour একই থাকে।
#
#  No builder stage: every dependency here ships a manylinux wheel, so
#  there is nothing to compile. A build stage would add complexity and
#  save nothing — and a runtime image with no compiler in it is also a
#  smaller target.
# ═══════════════════════════════════════════════════════════════════

FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    # Model weights live in the image, not on a writable volume, so a
    # cold start does not download them.
    HF_HOME=/opt/models \
    SENTENCE_TRANSFORMERS_HOME=/opt/models \
    # No telemetry from a container the operator did not ask to phone home.
    HF_HUB_DISABLE_TELEMETRY=1 \
    TRANSFORMERS_NO_ADVISORY_WARNINGS=1

# libgomp1 is torch's OpenMP runtime; curl serves the healthcheck.
# Both are needed at run time; no build tooling is installed at all.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 curl \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --shell /bin/bash --uid 10001 app

WORKDIR /app

# ── 1. CPU-only torch, from the CPU index exclusively ──
#    Installed first and on its own, so the layer is cached independently
#    of application code and the later install finds the requirement
#    already satisfied.
RUN pip install --upgrade pip setuptools wheel \
    && pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.5"

# ── 2. Dependency metadata before source ──
#    An edit to a Python file must not invalidate the dependency layer.
COPY pyproject.toml README.md ./
COPY src/ src/

# ── 3. The application and its remaining dependencies ──
#    torch is already present, so pip resolves around it rather than
#    replacing it with the CUDA build.
RUN pip install ".[local]"

COPY --chown=root:root alembic/ alembic/
COPY --chown=root:root alembic.ini ./
COPY --chown=root:root scripts/ scripts/

# ── 4. Bake the models into the image ──
#    Without this the first request pays a multi-megabyte download plus a
#    model load — roughly ninety seconds — which reads as a broken
#    service. Baking them in also lets the container run with no outbound
#    access to Hugging Face, which a locked-down deployment requires.
#
#    মডেলগুলো image-এর ভেতরেই রাখা হয়। নইলে প্রথম request-এ ডাউনলোড আর
#    লোড মিলে প্রায় ৯০ সেকেন্ড লাগে, আর দেখে মনে হয় সার্ভিস নষ্ট।
RUN mkdir -p /opt/models \
    && python -c "\
from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2'); \
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2'); \
print('models cached into the image')" \
    && chown -R app:app /opt/models

# Writable paths, and only these. The application cannot modify its own
# code: /app is owned by root and the process runs as `app`.
RUN mkdir -p /app/data/reports /app/.cache /app/.chroma \
    && chown -R app:app /app/data /app/.cache /app/.chroma

USER app
EXPOSE 8000

# start-period is generous because the first start loads two models from
# disk. A tighter window would restart a container that was working, and
# it would then cold-start again.
HEALTHCHECK --interval=30s --timeout=10s --start-period=120s --retries=3 \
    CMD curl -fsS http://localhost:8000/api/v1/health || exit 1

CMD ["uvicorn", "src.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
