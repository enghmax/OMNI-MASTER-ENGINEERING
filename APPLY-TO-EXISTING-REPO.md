# Apply v0.2.0 overlay

From the existing repository root, copy these files into the matching paths. Do not replace the `.git` folder or create a new repository.

1. Replace `src/omni_engineering/__init__.py` with this version.
2. Copy `registry.py`, `policy.py`, `audit.py`, `workflow.py`, and `tasks.py` into `src/omni_engineering/`.
3. Copy the four new test files into `tests/`.
4. Copy `examples/workflows/` and `docs/V0.2-CORE.md`.
5. Replace `docs/ROADMAP.md`.
6. In `pyproject.toml`, change project version from `0.1.0` to `0.2.0`.

Then run:
```bash
python -m pip install -e ".[dev]"
pytest -v
omni doctor
omni validate examples/omni.project.json
git status
git add .
git commit -m "Build OMNI Engineering Core v0.2.0"
git push
```
