# Documentation

The Fast-CrewAI documentation is built with MkDocs from `documentation/docs/` and published at
<https://docs.neullabs.com/fast-crewai/>.

- [Installation](https://docs.neullabs.com/fast-crewai/getting-started/installation/)
- [Quick start](https://docs.neullabs.com/fast-crewai/getting-started/quickstart/)
- [Configuration](https://docs.neullabs.com/fast-crewai/user-guide/configuration/)
- [Performance tuning](https://docs.neullabs.com/fast-crewai/user-guide/performance/)
- [API reference](https://docs.neullabs.com/fast-crewai/api/)
- [Architecture](https://docs.neullabs.com/fast-crewai/contributing/architecture/)
- [Troubleshooting](https://docs.neullabs.com/fast-crewai/contributing/troubleshooting/)

Edit the Markdown under `documentation/docs/` and preview it with:

```bash
uv sync --extra docs
uv run mkdocs serve -f documentation/mkdocs.yml
```

CI builds the site with `mkdocs build --strict` (`.github/workflows/ci.yml`), so a broken
link, or a page that is missing from the `nav` in `documentation/mkdocs.yml`, fails the build.
