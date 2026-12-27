from scripts.export_results import TARGET, render


def test_the_web_apps_examples_of_results_are_the_engines_own():
    """Fails when the engine writes a result in another way: the page must follow it."""
    assert TARGET.read_text(encoding="utf-8") == render(), (
        "Run: python services/api/scripts/export_results.py, then the web app's tests"
    )
