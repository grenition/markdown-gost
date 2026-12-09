# Build from the repository root.
# docker build -f docker/Dockerfile -t markdown-gost:local .
#
# Downstream services use the runtime image to share the engine, fonts and
# LibreOffice version tested in CI.
ARG PYTHON_BASE=python:3.13.15-slim-bookworm@sha256:ed86c82274b3c69b52fb5820f358f0bd7df0b603332063cb5c6e32bd220c3e6e

FROM ${PYTHON_BASE} AS base

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UNOSERVER_HOST=127.0.0.1 \
    UNOSERVER_PORT=2003 \
    UNOSERVER_UNO_PORT=2002

# Force IPv4 and retry the full apt operation to recover from dropped
# BuildKit connections to deb.debian.org.
ARG APT_OPTS="-o Acquire::ForceIPv4=true -o Acquire::Retries=10 -o Acquire::http::Pipeline-Depth=0 -o Acquire::http::No-Cache=true -o Acquire::http::Timeout=30 -o Acquire::https::Timeout=30"

RUN set -eux; \
    success=0; \
    for i in 1 2 3; do \
        apt-get $APT_OPTS update && \
        apt-get $APT_OPTS upgrade -y --with-new-pkgs && \
        apt-get $APT_OPTS install -y --no-install-recommends \
            libreoffice-core \
            libreoffice-writer \
            libreoffice-math \
            python3-uno \
            fonts-liberation \
            fonts-liberation2 \
            fonts-dejavu \
            fonts-dejavu-core \
            fonts-cantarell \
            fonts-noto-core \
            poppler-utils \
            curl \
            ca-certificates \
            tini \
            netcat-openbsd \
        && { success=1; break; } \
        || { echo "apt attempt $i failed, retrying..."; \
             apt-get $APT_OPTS -f install -y || true; \
             sleep $((i * 5)); }; \
    done; \
    [ "$success" = "1" ] || { echo "apt install failed after 3 attempts"; exit 1; }; \
    /usr/lib/libreoffice/program/soffice.bin --version > /dev/null; \
    rm -rf /var/lib/apt/lists/*

# Debian bookworm ships pandoc 2.17. The import pipeline needs >= 2.19,
# so verify the upstream package against the checksum for this architecture.
ARG PANDOC_VERSION=3.1.13
ARG PANDOC_SHA256_AMD64=b51029afd2e302679aabb9464cd96bda378145d48bb853bd32d93c57b93a293d
ARG PANDOC_SHA256_ARM64=960c88d7286e8a4b4c438f6fac6b6d7ea8f1db7b255ba1f99a30ff8cd466dd40
RUN set -eux; \
    deb_arch="$(dpkg --print-architecture)"; \
    case "$deb_arch" in \
        amd64) pandoc_sha256="${PANDOC_SHA256_AMD64}" ;; \
        arm64) pandoc_sha256="${PANDOC_SHA256_ARM64}" ;; \
        *) echo "unsupported arch for pandoc .deb: $deb_arch"; exit 1 ;; \
    esac; \
    curl -fsSL --retry 5 --retry-delay 3 -o /tmp/pandoc.deb \
        "https://github.com/jgm/pandoc/releases/download/${PANDOC_VERSION}/pandoc-${PANDOC_VERSION}-1-${deb_arch}.deb"; \
    echo "${pandoc_sha256}  /tmp/pandoc.deb" | sha256sum -c -; \
    dpkg -i /tmp/pandoc.deb; \
    rm /tmp/pandoc.deb; \
    pandoc --version | head -1 | grep -q 'pandoc 3\.' || { echo "pandoc version check failed"; exit 1; }

# unoserver uses the system Python because python3-uno installs its
# LibreOffice bindings there. The engine connects over XML-RPC.
RUN python -m pip install "pip>=26.3,<27" \
    && python -m pip --python /usr/bin/python3 install --break-system-packages \
        "unoserver==3.2"

WORKDIR /app

FROM base AS deps

ENV PATH=/usr/local/bin:/opt/poetry/bin:$PATH \
    POETRY_VIRTUALENVS_CREATE=false \
    POETRY_NO_INTERACTION=1

RUN python -m venv /opt/poetry \
    && /opt/poetry/bin/python -m pip install "poetry>=2.0,<3"

COPY pyproject.toml poetry.lock ./
RUN poetry install --no-root --without dev

FROM deps AS test

RUN poetry install --no-root
RUN playwright install --with-deps chromium

COPY src ./src
COPY README.md ./
RUN poetry install --only-root

COPY tests ./tests
COPY docs ./docs
COPY skills ./skills
COPY pytest.ini mypy.ini ruff.toml ./

COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh \
    && mkdir -p /tmp/lo-profile && chmod 1777 /tmp/lo-profile

ENV APP_MODE=test \
    LO_USER_PROFILE=/tmp/lo-profile \
    PYTHONPATH=/app/src

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh"]
CMD ["pytest", "-v"]

FROM deps AS package

COPY src ./src
COPY README.md ./
RUN poetry install --only-root

FROM base AS runtime

COPY --from=package /usr/local/lib/python3.13/site-packages/ /usr/local/lib/python3.13/site-packages/
COPY --from=package /usr/local/bin/ /usr/local/bin/
COPY --from=package /app/src/ ./src/

COPY docker/entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh \
    && mkdir -p /tmp/lo-profile && chmod 1777 /tmp/lo-profile

RUN groupadd --gid 10001 markdown-gost \
 && useradd --uid 10001 --gid 10001 --no-create-home \
      --home-dir /tmp/markdown-gost-home --shell /usr/sbin/nologin markdown-gost
ENV HOME=/tmp/markdown-gost-home \
    XDG_CACHE_HOME=/tmp/markdown-gost-home/.cache \
    XDG_CONFIG_HOME=/tmp/markdown-gost-home/.config \
    LO_USER_PROFILE=/tmp/lo-profile \
    APP_MODE=cli \
    PYTHONPATH=/app/src

USER 10001:10001

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/entrypoint.sh", "markdown-gost"]
CMD ["--help"]
