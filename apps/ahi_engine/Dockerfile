FROM python:3.13-slim

RUN addgroup --system ahi && adduser --system --ingroup ahi ahi
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssl \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "zeroconf==0.147.0"

WORKDIR /app
COPY engine ./engine
COPY apps/ahi_engine/run.sh /run.sh
RUN chmod 0555 /run.sh

EXPOSE 8443
USER ahi
ENTRYPOINT ["/run.sh"]
