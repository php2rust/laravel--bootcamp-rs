<a href="https://php2rust.io"><img src="https://raw.githubusercontent.com/php2rust/.github/main/php2rust.svg" alt="php2rust — PHP to Rust" width="360" height="88"></a>

[Website](https://php2rust.io) · [All projects](https://github.com/php2rust)

_php2rust is an independent project. It is not affiliated with, or endorsed by, the authors of the original PHP software._

# laravel--chirper-axum-rs

## Purpose

The main purpose of php2rust is to support the migration of applications
built on PHP's Symfony framework to Rust. The long-term goal is to replace
all non-Rust code in those applications while preserving application behavior.

Dependencies are ported as separate projects to keep the code modular,
reduce complexity, and make each component easier to develop and maintain.

**These ports are migration components, not drop-in replacements for PHP
packages.** They provide building blocks for converting applications to Rust;
they are not intended to be installed in an existing PHP application as
package substitutes. Supported behavior is limited to each project's
documented scope.

A Rust port of **Chirper**, the demo app from the official
[Laravel Bootcamp](https://github.com/laravel/bootcamp) (Laravel 12, Blade, Tailwind, SQLite).

It is a route-for-route conversion: same pages, same markup, same messages,
same database schema. It exists as a small before/after case study for
migrating a Laravel site to Rust.

This is an unofficial port. It is not affiliated with or endorsed by Laravel.

There are two ports of the same demo, so that they can be compared. This one uses
axum, Askama and rusqlite, without Laravel. The other one,
[laravel--chirper-laravel-rs](https://github.com/php2rust/laravel--chirper-laravel-rs),
uses Laravel for Rust, and its README compares the speed and memory of both ports
and the PHP original. The program and the crate here keep the name `chirper-rs`.

## Stack

| | Laravel original | This port |
|---|---|---|
| Language / framework | PHP 8.2+, Laravel 12 | Rust, [axum](https://github.com/tokio-rs/axum) |
| Templates | Blade | [Askama](https://github.com/askama-rs/askama) (compiled into the binary) |
| Database | SQLite via Eloquent | SQLite via [rusqlite](https://github.com/rusqlite/rusqlite) and [deadpool-sqlite](https://github.com/deadpool-rs/deadpool), bound parameters only |
| Sessions | Laravel session + CSRF middleware | [tower-sessions](https://github.com/maxcountryman/tower-sessions) + per-session CSRF token |
| Passwords | bcrypt, cost 12 | bcrypt, cost 12, written in PHP's `$2y$` format |

## Routes

| Route | Behaviour |
|---|---|
| `GET /` | Latest 50 chirps |
| `POST /chirps` | Create (signed-in only) |
| `GET /chirps/{id}/edit` | Edit form (owner only) |
| `POST /chirps/{id}` with `_method=PUT` / `DELETE` | Update / delete (owner only) |
| `GET`, `POST /register` | Create account (guests only) |
| `GET`, `POST /login` | Sign in (guests only) |
| `POST /logout` | Sign out |

## What the port adds

- A strict Content-Security-Policy. The one inline `onclick` handler in the
  original became `static/confirm.js`, so no inline script is allowed to run.
- `X-Frame-Options`, `X-Content-Type-Options` and `Referrer-Policy` headers.
- Login takes the same time whether or not the email exists.
- Error detail is logged server-side and never shown to visitors.

## What is not identical

- "Remember me" extends the session to 30 days instead of issuing a separate
  remember-token cookie.
- Sessions are rows in Laravel's `sessions` table, but the content is not PHP's. A
  visitor signed in to one app is not signed in to the other. If the PHP app uses
  the same file, it also deletes rows older than its own session lifetime, so
  "Remember me" can end early there.
- There is no limit on failed sign-ins. The original has none either.
- Email validation is a simple shape check, not Laravel's full RFC validator.
- "x weeks/months ago" wording is approximated for dates older than a week.

## Running

The stylesheet in `static/build/app.css` is the one the original app's own build
produces (`npm run build`, then `public/build/assets/app-*.css`), copied here
unchanged so both sites render from identical CSS.

```bash
cargo run -- seed   # optional: 3 demo users and 6 chirps (password: "password")
cargo run           # http://127.0.0.1:8002
```

Settings (environment variables): `DATABASE_PATH` (default `database.sqlite`),
`BIND_ADDR` (default `127.0.0.1:8002`), `STATIC_DIR` (default `static`),
`COOKIE_SECURE=true` when serving over HTTPS.

`DATABASE_PATH` can point at a database created by the Laravel app's own
migrations; both apps can read and write the same file.

```bash
cargo test
```

### Port check

`python scripts/port_check.py` runs every check a change must pass:
`cargo +nightly fmt --all --check` (rustfmt.toml has nightly-only options),
`cargo clippy --workspace --all-targets -- -D warnings` and
`cargo test --workspace --all-features`. It runs them all, lists the failures
at the end and exits non-zero if any failed. The compiler version is pinned in
`rust-toolchain.toml`.

## Container image and measurements

`docker build -t chirper-rs .` produces a static binary on an empty base image
(about 7 MB), running as a non-root user. The dependency list is embedded with
cargo-auditable so scanners such as Trivy can check it.

`bench/laravel.Dockerfile` builds a production-style image of the Laravel
original (Apache, OPcache, cached config) for comparison; build it from a
checkout of laravel/bootcamp with `-f`. One run on one desktop, each container
limited to 2 CPUs and 512 MB, 50 connections to `/` for 30 seconds:

| | Laravel image | This port |
|---|---|---|
| Pages served | 3,842 | 174,944 |
| Median response | about 100 ms | about 6 ms |
| Peak memory | 170 MB | 37 MB |
| Image size | 539 MB | 7 MB |
| Trivy 0.76.2 findings | 1,431 (all OS packages) | 0 |

Most of the Trivy difference comes from the Debian base of `php:8.4-apache`;
`php:8.4-fpm-alpine` alone had one finding. Laravel Octane was not tested.

This table is from November 2026, when the port used sqlx and kept its sessions in
memory. Do not mix it with the next table, which is from a different computer.

A scan is correct only for its date. On 2026-12-29, Trivy 0.77.0 found one problem in
this port (`cookie` 0.18.2, CVE-2026-140014), and `cargo audit` found six. After a
package update on the same day, both found none.

## Comparison with Laravel for Rust

Laravel for Rust 0.7.0 also runs on axum. To see what the framework costs, and not
what a different database driver costs, this port uses the same parts and settings:

| | Both ports |
|---|---|
| Driver | rusqlite 0.43.0 with its bundled SQLite |
| Settings | WAL, `synchronous = normal`, foreign keys on, 5 seconds of busy timeout |
| Pool | 10 connections, the last one used is taken first |
| Allocator | mimalloc |
| Sessions | A new row in the `sessions` table for each new visitor |

Measured on 2026-12-30 on a cloud computer with 4 virtual CPUs (Intel Xeon, 2.10 GHz).
Each application ran alone in a container with 2 CPUs and 512 MB. The load tool, oha
1.17.0, used the other 2 CPUs, with 50 connections to `/` for 10 seconds, after 4
seconds of warm-up. The page shows 50 of 200 chirps. The numbers are the median of
three rounds; every answer had status 200.

| | Pages in a second (lowest to highest) | Middle wait |
|---|---|---|
| Laravel for PHP 12.78.0, default settings | 100 (90 to 106) | 245 ms |
| Laravel for PHP, with the SQLite settings above | 122 (119 to 126) | 388 ms |
| **Laravel for Rust 0.7.0** | **1,180 (1,146 to 1,248)** | **43 ms** |
| This port before the change: sqlx, sessions in memory | 1,140 (1,113 to 1,208) | 44 ms |
| The same, with mimalloc | 1,551 (1,537 to 1,673) | 32 ms |
| The same, with rusqlite and the settings above | 2,980 (2,877 to 3,051) | 17 ms |
| **This port: the same, with sessions in the database** | **2,076 (2,053 to 2,359)** | **23 ms** |

- Compare the two bold rows. For this page, the port without the framework answers
  about 1.8 times as many requests.
- The work is still not identical. Laravel for Rust reads the authors with a second
  query, and this port uses one join.
- Both bold rows used 78 to 89 MB of memory at most, and PHP 190 to 207 MB.
- Only `/`, SQLite and one computer were tested. PHP ran in Apache, without Octane.
- Under this load, some connection is always reading, so SQLite does not empty its
  write-ahead log by itself. It grew to more than 300 MB in 8 seconds. This port now
  runs `wal_checkpoint(restart)` in 2 requests of 100, and the log stayed at 5 MB.

Each run is in `bench/load-results.json`, and `bench/load.py` is the test. It expects
these images: `chirper:php` and `chirper:php-wal` from the `bench` folder of the
[other port](https://github.com/php2rust/laravel--chirper-laravel-rs), `chirper:rust`
from its `Dockerfile`, and the versions of this port as the `chirper:ax-*` tags that
the script lists. `bench/seed.py` in the other port makes the database. For this test,
the Rust programs were built with `cargo build --release` and not `cargo auditable`.

## Credits and licence

MIT. Templates, markup and static assets are derived from
[laravel/bootcamp](https://github.com/laravel/bootcamp), whose `composer.json`
declares the MIT licence. The Chirper and Laravel logos in the layout belong to
Laravel and are kept only so the port can be compared with the original.

