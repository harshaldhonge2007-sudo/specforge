FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git less ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /workspace
COPY pyproject.toml README.md TECHNICAL.md ./
COPY specforge ./specforge
COPY bin ./bin
COPY cassettes ./cassettes
COPY click ./click

RUN pip install --no-cache-dir -e ./click pytest==8.4.1 openai>=1.40.0 \
 && pip install --no-cache-dir --no-deps -e .

CMD ["specforge", "run", "--repo", "./click", "--commit", "8b19813f2bfca99f1018a587a8cf54fc959f2e5d", "--n", "5", "--replay"]
