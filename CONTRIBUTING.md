# Contributing

Bug reports, Linux cloud-init fixes and pull requests are welcome.

## Development

`vmlab` is Bash and standard-library Python 3.10+. No build step is required; run `./vmlab` directly from a checkout.

```sh
python3 -m pytest -v                         # or: python3 -m unittest discover -s tests
```

All tests use stub binaries and local Unix sockets, so they need no VMs, libvirt daemon or root access.

## Before a pull request

Run the same checks CI runs:

```sh
bash -n vmlab install.sh
sh -n .github/bump-version
shellcheck vmlab install.sh .github/bump-version
shfmt -d -i 4 -ci -bn vmlab install.sh .github/bump-version
ruff check .
ruff format --check .
basedpyright --warnings
npx --yes prettier@3.9.6 --check .
python3 -m pytest -v
```

Commit messages: imperative, sentence case, no full stop, under 72 characters. Put formatting-only changes in their own commit and list user-visible changes under `## [Unreleased]` in `CHANGELOG.md`.

## Releasing

To rehearse a release archive build without publishing, run `release.yml` via `workflow_dispatch`.
