from scripts.export_openapi import TARGET, render


def test_committed_openapi_schema_is_current():
    """Fails when the API changed but the shared types were not regenerated."""
    assert TARGET.read_text(encoding="utf-8") == render(), "Run: npm run generate:types"
