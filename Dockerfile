FROM python:3.13-slim

RUN addgroup --system ahi && adduser --system --ingroup ahi ahi
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssl \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "zeroconf==0.147.0"

WORKDIR /app
COPY engine ./engine

ENV AHI_HOST=0.0.0.0
ENV AHI_PORT=8443
ENV AHI_DATA_DIR=/data

VOLUME ["/data"]
EXPOSE 8443
USER ahi
CMD ["python3", "-m", "engine"]
