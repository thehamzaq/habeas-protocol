# Habeas Protocol — reproducible build environment.
#
# Goal: clone the repo, run `docker build -t habeas .`, then
#       `docker run --rm habeas make test` and have all 1980 property
#       invariants, every Catala typecheck and every conformance and
#       differential test pass without touching the host.
#
# Sized for `make test`. Postgres + the dashboard are not set up here; this
# image only runs the rules.

FROM ubuntu:26.04

ENV DEBIAN_FRONTEND=noninteractive
ENV LANG=C.UTF-8
ENV LC_ALL=C.UTF-8

# OS-level deps:
#   - opam: builds the OCaml compiler and Catala
#   - python3 — reference evaluators + property tests
#   - postgresql-client — `psql` CLI used by api/server.py
#   - git — used by some scripts
#   - build-essential, m4, pkg-config, bubblewrap — opam build deps
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        m4 \
        pkg-config \
        bubblewrap \
        unzip \
        curl \
        ca-certificates \
        git \
        sudo \
        opam \
        libgmp-dev \
        zlib1g-dev \
        libffi-dev \
        ninja-build \
        python3 \
        postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Catala via opam, at the version CI uses (.catala-version). Allow opam to
# auto-install system dependencies via apt (depexts) so we don't have to
# track every transitive system package by hand. The `OPAMCONFIRMLEVEL`
# var makes opam answer all interactive prompts (including the apt-install
# confirmation triggered by --depext) with yes.
ENV OPAMCONFIRMLEVEL=unsafe-yes
ENV OPAMYES=1
COPY .catala-version /tmp/catala-version
RUN opam init --disable-sandboxing --bare --reinit -y \
    && opam switch create catala 4.14.2 -y \
    && eval "$(opam env --switch=catala)" \
    && opam install -y --confirm-level=unsafe-yes "catala.$(cat /tmp/catala-version)"

ENV OPAMROOT=/root/.opam
ENV PATH="/root/.opam/catala/bin:${PATH}"

WORKDIR /app

# No pip step: everything `make test` runs is stdlib-only.
COPY . .

# Default: run the full test pass. Override with `docker run … <other-cmd>`.
CMD ["bash", "-lc", "eval $(opam env --switch=catala) && make test"]
