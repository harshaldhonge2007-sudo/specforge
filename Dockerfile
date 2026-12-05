FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

RUN apt-get update \
 && apt-get install -y --no-install-recommends git less ca-certificates diffutils \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace

COPY vendor/click.bundle /tmp/click.bundle
RUN git clone -b pinned-base /tmp/click.bundle /workspace/click \
 && rm -f /tmp/click.bundle \
 && test "$(git -C /workspace/click rev-parse HEAD)" = "8b19813f2bfca99f1018a587a8cf54fc959f2e5d"

COPY pyproject.toml README.md TECHNICAL.md PROVENANCE.md ./
COPY specforge ./specforge
COPY bin ./bin
COPY cassettes ./cassettes
COPY outputs ./outputs
COPY scripts ./scripts

RUN pip install --no-cache-dir -e ./click pytest==8.4.1 "openai>=1.40.0" \
 && pip install --no-cache-dir --no-deps -e . \
 && chmod +x /workspace/bin/specforge /workspace/scripts/docker_entrypoint.sh

CMD ["/bin/bash", "/workspace/scripts/docker_entrypoint.sh"]
