import json
from pathlib import Path

import pytest

from harness.config import load_settings
from harness.webfetch import WebFetchTool, frame_page, html_to_text, page_url_problem, pin_address


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/x",
        "file:///etc/passwd",
        "http://user:pw@example.com/",
        "http://localhost:8080/",
        "http://api.localhost/",
        "http://127.0.0.1/",
        "http://10.0.0.8/",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/",
        "http://[::ffff:192.168.1.1]/",
        "https://example.com/" + "a" * 2100,
    ],
)
def test_unsafe_urls_are_refused(url: str) -> None:
    assert page_url_problem(url) is not None


def test_public_urls_pass() -> None:
    assert page_url_problem("https://example.com/docs?q=1") is None
    assert page_url_problem("http://93.184.215.14/") is None


def test_a_name_resolving_to_a_private_address_is_refused() -> None:
    with pytest.raises(ValueError, match="non-public"):
        pin_address("internal.example.com", 443, lambda h, p: ["93.184.215.14", "10.1.2.3"])
    assert pin_address("example.com", 443, lambda h, p: ["93.184.215.14"]) == "93.184.215.14"


def test_the_tool_refuses_before_connecting() -> None:
    tool = WebFetchTool(resolve=lambda h, p: ["192.168.0.10"])
    r = tool.run({"url": "https://intranet.example.com/", "purpose": "read docs"})
    assert not r.success and "non-public" in r.output
    assert "purpose is required" in tool.run({"url": "https://example.com/", "purpose": " "}).output


def test_page_text_is_extracted_and_framed_as_untrusted() -> None:
    text = html_to_text("<html><script>evil()</script><h1>Title</h1><p>Body</p></html>")
    assert text == "Title\nBody"
    framed = frame_page("https://example.com/", text)
    assert "untrusted data" in framed and "<untrusted-page>\nTitle" in framed


def test_settings_prefer_the_local_file_and_env_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "harness.json").write_text(json.dumps({"model_url": "https://llm.example.com/v1"}))
    s = load_settings(tmp_path)
    assert s.model_url == "https://llm.example.com/v1" and s.source.endswith("harness.json")
    (tmp_path / "harness.local.json").write_text(
        json.dumps({"model_name": "mine", "_comment": "x"})
    )
    monkeypatch.setenv("HARNESS_PROVIDER", "anthropic")
    s = load_settings(tmp_path)
    assert (s.model_name, s.provider) == ("mine", "anthropic") and s.source.endswith(
        "harness.local.json"
    )


def test_the_committed_config_holds_example_values_only() -> None:
    committed = json.loads((Path(__file__).parent.parent / "harness.json").read_text())
    assert "example.com" in committed["model_url"]
