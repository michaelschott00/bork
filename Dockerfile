FROM localhost/pi:latest

WORKDIR /workdir

# Install system packages
USER root
ENV DEBIAN_FRONTEND=noninteractive
COPY packages.txt .
RUN apt update -y \
    && xargs apt -y install < packages.txt \
    && rm packages.txt \
    && rm -rf /var/lib/apt/lists/*
USER ${AGENT_USER}
