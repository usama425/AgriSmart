# Contributing to AgriSmart

Thanks for helping improve AgriSmart. Bug reports, ideas and pull requests are all welcome.

## Branches

| Branch | Frappe |
|---|---|
| `version-16` (default) | v16 |
| `version-15` | v15 |
| `version-14` | v14 |

Open pull requests against `version-16`. Fixes that also apply to older releases are cherry-picked to `version-15` and `version-14`.

## Development setup

```bash
bench init --frappe-branch version-16 frappe-bench && cd frappe-bench
bench get-app https://github.com/usama425/AgriSmart --branch version-16
bench new-site dev.localhost
bench --site dev.localhost install-app agri_smart
bench --site dev.localhost set-config developer_mode 1
bench start
```

## Code style

The project uses [ruff](https://docs.astral.sh/ruff/) with the settings in `pyproject.toml` (tabs, line length 110):

```bash
ruff check .
ruff format .
```

## Tests

```bash
bench --site dev.localhost set-config allow_tests true
bench --site dev.localhost run-tests --app agri_smart
```

Test modules:

- `agri_smart.tests.test_calculations`
- `agri_smart.tests.test_crops`
- `agri_smart.tests.test_finance`
- `agri_smart.tests.test_harvest`
- `agri_smart.tests.test_livestock`
- `agri_smart.tests.test_permissions`
- `agri_smart.tests.test_stock`
- `agri_smart.tests.test_weather`

Add or update tests for any behaviour you change.

## Reporting issues

Use the [issue forms](https://github.com/usama425/AgriSmart/issues/new/choose) and include your branch, Frappe version and the full traceback from the Error Log.
