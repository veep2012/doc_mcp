import sys
import textwrap

import pytest

from docmcp.index_store import count_pages, list_pages
from smoke_support import (
    print_smoke_context,
    run_checked,
    running_static_site,
    smoke_artifact_root,
    smoke_env,
    smoke_log_file,
)
from test_support import REPO_ROOT


@pytest.mark.smoke
@pytest.mark.crawl_smoke
@pytest.mark.parametrize(
    "seed_path", ["", "docs/welcome.html?lang=en"], ids=["root-seed", "file-seed"]
)
def test_crawl_cli_indexes_containerized_static_site(seed_path):
    """TS-TF-007 and TS-TF-024 in testing_framework_test_scenarios.md."""
    runtime_root = smoke_artifact_root("crawl")
    site_root = runtime_root / "site"
    (site_root / "docs").mkdir(parents=True)
    (site_root / "docs-old").mkdir()
    (site_root / "index.html").write_text(
        "<!doctype html><html><head><title>Home</title></head><body><main><h1>Home</h1><p>Welcome.</p>"
        '<a href="/docs/guide.html">Guide</a></main></body></html>',
        encoding="utf-8",
    )
    (site_root / "docs" / "guide.html").write_text(
        "<!doctype html><html><head><title>Guide</title></head><body><main><h1>Guide</h1><p>Alpha beta smoke content.</p>"
        '<a href="/index.html">Home</a></main></body></html>',
        encoding="utf-8",
    )
    (site_root / "docs" / "welcome.html").write_text(
        "<!doctype html><title>Welcome</title><main><h1>Welcome</h1>"
        '<a href="guide.html">Guide</a><a href="/docs-old/guide.html">Old guide</a></main>',
        encoding="utf-8",
    )
    (site_root / "docs-old" / "guide.html").write_text(
        "<!doctype html><title>Old guide</title><main>Archived content.</main>",
        encoding="utf-8",
    )

    with running_static_site(site_root) as base_url:
        start_url = base_url + seed_path
        guide_url = f"{base_url}docs/guide.html"
        outside_url = f"{base_url}docs-old/guide.html"
        config_path = runtime_root / "config" / "sites.yaml"
        config = (
            textwrap.dedent(
                f"""
                sites:
                  - name: "Smoke Docs"
                    url: "{base_url}"
                    auth_required: false
                    session_file: null
                    crawl:
                      start_url: "{start_url}"
                      max_depth: 2
                      delay_seconds: 0
                      allow_patterns:
                        - "{base_url}*"
                      deny_patterns: []
                      block_images: true
                      ignore_anchor_links: true
                      ignore_https_errors: false
                    index_file: "index/smoke.db"
                """
            ).strip()
            + "\n"
        )
        config_path.write_text(config, encoding="utf-8")

        print_smoke_context(
            "crawl smoke",
            [
                ("site", "Smoke Docs"),
                ("start_url", start_url),
                ("runtime_root", str(runtime_root)),
                ("index_file", str(runtime_root / "index" / "smoke.db")),
                ("log_file", str(smoke_log_file(runtime_root, "crawl.log"))),
            ],
        )

        command = [sys.executable, "crawl_cli.py", "--site", "Smoke Docs", "--headless"]
        run_checked(
            command,
            cwd=REPO_ROOT,
            env=smoke_env(runtime_root),
            timeout=180,
            description="Running crawl smoke test",
            log_path=smoke_log_file(runtime_root, "crawl.log"),
            echo_output=True,
        )

        index_file = str(runtime_root / "index" / "smoke.db")
        if not seed_path:
            assert count_pages(index_file) >= 2
            assert {"Home", "Guide"} <= {page["title"] for page in list_pages(index_file)}
            return

        assert {page["url"] for page in list_pages(index_file)} == {start_url, guide_url}

        config_path.write_text(
            config.replace("index/smoke.db", "index/reindex.db"), encoding="utf-8"
        )
        reindex = run_checked(
            [*command, "--pages", guide_url, outside_url],
            cwd=REPO_ROOT,
            env=smoke_env(runtime_root),
            timeout=180,
            description="Running targeted reindex smoke test",
            log_path=smoke_log_file(runtime_root, "reindex.log"),
            echo_output=True,
        )
        reindex_file = str(runtime_root / "index" / "reindex.db")
        assert [page["url"] for page in list_pages(reindex_file)] == [guide_url]
        assert "Targeted reindex summary: indexed=1 skipped=1 failed=0" in reindex.stdout
        assert "Targeted reindex reasons: out_of_scope=1" in reindex.stdout
