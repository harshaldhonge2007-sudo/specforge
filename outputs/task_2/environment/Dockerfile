FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
RUN apt-get update && apt-get install -y --no-install-recommends git less && rm -rf /var/lib/apt/lists/*
RUN useradd -m -s /bin/bash agent
WORKDIR /app
RUN git clone https://github.com/pallets/click.git . \
 && git checkout 8b19813f2bfca99f1018a587a8cf54fc959f2e5d \
 && rm -rf .git \
 && git init -q \
 && git config --system --add safe.directory /app \
 && git config user.email t@t && git config user.name t \
 && git add -A && git commit -q -m "base 8b19813f2bfca99f1018a587a8cf54fc959f2e5d" \
 && pip install --no-cache-dir -e . pytest==8.4.1 \
 && chown -R agent:agent /app
