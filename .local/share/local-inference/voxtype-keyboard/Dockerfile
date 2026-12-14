FROM docker.io/library/ubuntu:22.04@sha256:08ea48a03a3e78ebc7cd526e6a275053223aadd88bfc09cc49b06d5281525fde
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential meson ninja-build pkg-config binutils \
    libwayland-dev libxkbcommon-dev git \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
