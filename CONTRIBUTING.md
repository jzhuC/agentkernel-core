# Contributing to AgentKernel

AgentKernel is a small project with a clear first principle. A run should be inspectable, resumable, and safe to replay.

## Development setup

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e .
python -m unittest discover -s tests -v
```

Release tooling is listed in `requirements-dev.txt`.

```bash
python -m pip install -r requirements-dev.txt
python -m build
python -m twine check dist/*
```

## Pull requests

- Keep one change focused in each pull request.
- Add a regression test for storage and runner behavior.
- Do not add network calls to tests.
- Do not persist secrets in fixtures, logs, or snapshots.
- Keep the CLI usable without a cloud account.

## Good first issues

- Add redaction tests for common token formats.
- Add a trace export format.
- Add an artifact manifest.
- Add a Docker backend behind an explicit flag.
- Improve error messages and documentation.
