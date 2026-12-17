FROM mcr.microsoft.com/devcontainers/python:1-3.12-bullseye

USER root

# The base image ships an optional Yarn apt repository whose signing key is no
# longer available, which makes apt-get update fail during devcontainer feature
# installation (including the SSH server feature). Drop that unused repo so apt
# can install features cleanly.
RUN rm -f /etc/apt/sources.list.d/yarn.list /etc/apt/sources.list.d/yarn*.list \
    && rm -rf /var/lib/apt/lists/*
