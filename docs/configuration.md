# Project configuration

The example configuration is `examples/omni.project.json`. Its contract is also described by `schemas/omni.project.schema.json`.

| Field | Allowed values / type |
|---|---|
| `project.name` | Non-empty string |
| `project.description` | Non-empty string |
| `project.version` | Non-empty string |
| `operation.mode` | `local` or `hybrid` |
| `operation.autonomy` | `controlled` or `supervised` |
| `security.level` | `standard`, `strict`, or `maximum` |
| `security.human_approval_required` | Boolean |
| `quality.testing` | `basic` or `strict` |
| `quality.zero_cost_core` | Boolean |

Run `omni validate examples/omni.project.json` to validate the file. The CLI currently supports JSON only.
