# syntax=docker/dockerfile:1

# Build: a fully static release binary (musl), with the templates baked in.
# cargo-auditable records the dependency list inside the binary so that image
# scanners such as Trivy can check the crates it was built from.
#
# The base image is pinned by digest (rust:1.100.1-alpine, multi-arch index);
# rust-toolchain.toml pins the same compiler. To update both, change the tag
# and the digest (`docker buildx imagetools inspect rust:<version>-alpine`)
# together with rust-toolchain.toml.
FROM rust:1.100.1-alpine@sha256:18f976945a72e7862f00f6aa3b3c96e4abb0db4316dbb098498b0eb1b936c915 AS build
RUN apk add --no-cache musl-dev
# Its own layer, so it is built once and reused until this line changes.
RUN cargo install cargo-auditable --locked --version 0.7.8
WORKDIR /app
# The pinned toolchain (and the components it lists) is installed in a cached
# layer, before the sources, so editing code does not download it again.
COPY rust-toolchain.toml ./
RUN rustup toolchain install && cargo --version
COPY Cargo.toml Cargo.lock ./
COPY src src
COPY templates templates
# BuildKit cache mounts keep the crate registry, git checkouts and target/
# between builds, so a code change recompiles only this crate. target/ lives
# in the mount, so the binary is copied out of it into the image layer.
RUN --mount=type=cache,id=chirper-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=chirper-cargo-git,target=/usr/local/cargo/git \
    --mount=type=cache,id=chirper-target,target=/app/target \
    cargo auditable build --release --locked \
    && cp target/release/chirper-rs /usr/local/bin/chirper-rs \
    && mkdir /data

# Run: an empty image. No operating system packages, shell or package manager;
# only the binary and its static files, as a non-root user.
FROM scratch
COPY --from=build /usr/local/bin/chirper-rs /app/chirper-rs
COPY --from=build --chown=65532:65532 /data /data
COPY static /app/static
WORKDIR /app
USER 65532:65532
ENV BIND_ADDR=0.0.0.0:8080 \
    DATABASE_PATH=/data/database.sqlite
EXPOSE 8080
ENTRYPOINT ["/app/chirper-rs"]
