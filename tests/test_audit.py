import json
from omni_engineering.audit import AuditLogger

def test_audit_logger_appends_jsonl(tmp_path):
    path = tmp_path / "logs" / "audit.jsonl"
    AuditLogger(path).record("workflow.validate", "success", {"workflow": "sample"})
    row = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert row["event"] == "workflow.validate"
    assert row["outcome"] == "success"
