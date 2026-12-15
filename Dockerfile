FROM python:3.13-slim

RUN addgroup --system --gid 10001 ahi \
    && adduser --system --uid 10001 --ingroup ahi --no-create-home ahi
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssl util-linux \
    && rm -rf /var/lib/apt/lists/*

COPY engine/requirements.txt /tmp/requirements-engine.txt
RUN python -m pip install --no-cache-dir -r /tmp/requirements-engine.txt

WORKDIR /app
COPY engine ./engine
COPY apps/ahi_engine/run.sh /usr/local/bin/ahi-entrypoint
RUN chmod 0555 /usr/local/bin/ahi-entrypoint \
    && install -d -o ahi -g ahi -m 0700 /data

ENV AHI_HOST=0.0.0.0
ENV AHI_PORT=8443
ENV AHI_DATA_DIR=/data

VOLUME ["/data"]
EXPOSE 8443
ENTRYPOINT ["/usr/local/bin/ahi-entrypoint"]
