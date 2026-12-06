"""Live browser regression. Start FastAPI and Vite first. Optional --live-ai calls Ollama."""

import argparse
import os
from pathlib import Path
import tempfile
import zipfile

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def walkthrough(page, live_ai, output):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto("http://127.0.0.1:5173")
    page.get_by_text("MCP connected", exact=False).wait_for()
    nav = lambda name: page.get_by_role("button", name=name, exact=True).click()
    source_lines = (
        ["static int first = 077;"]
        + [""] * 120
        + ["static int middle = 012;", "static int nearby = 013;"]
        + [""] * 150
        + ["static int last = 014;"]
    )
    source = "\n".join(source_lines)
    nav("Analysis Engine")
    page.locator('input[accept=".c"]').set_input_files(
        {"name": "long.c", "mimeType": "text/plain", "buffer": source.encode()}
    )
    page.get_by_placeholder("Search rule or message...").wait_for()

    def select(line):
        card = page.locator("div.cursor-pointer").filter(
            has=page.get_by_text(f"Line {line}", exact=True)
        )
        card.click()
        page.locator(".monaco-diff-editor .misra-selected-line").wait_for()
        expected = source_lines[line - 1].index("0") + 1
        # Read the actual mounted editor API from the already-loaded Vite dependency.
        page.wait_for_function(
            """async ([line,column])=>{
          const url=performance.getEntriesByType('resource').map(r=>r.name).find(n=>n.includes('monaco-editor_editor_editor') && n.includes('api'));
          if(!url) return false;
          const api=await import(url);
          const diff=api.editor.getDiffEditors().at(-1);
          if(!diff)return false;
          const e=diff.getOriginalEditor();
          const pos=e.getPosition();
          return pos?.lineNumber===line && pos.column===column &&
            e.getVisibleRanges().some(r=>r.startLineNumber<=line && r.endLineNumber>=line) &&
            e.getModel().getAllDecorations().filter(d=>d.options.className==='misra-selected-line').length===1
        }""",
            arg=[line, expected],
            timeout=12000,
        )

    for line in (1, 122, 123, len(source_lines), 122):
        select(line)
    page.get_by_placeholder("Search rule or message...").fill("7.1")
    select(1)
    print(
        "Monaco: first, middle, adjacent, last, repeat, filtered selection and single decoration passed",
        flush=True,
    )
    if live_ai:
        with page.expect_response(
            lambda r: r.url.endswith("/api/explain"), timeout=180000
        ) as got:
            nav("Ask AI")
        response = got.value
        assert response.ok, response.text()
        ai = response.json()["structured"]
        assert "077" in ai["finding"] + ai["fix"]
        page.get_by_text("Proposed change", exact=True).wait_for()
        page.get_by_title("Close Ask AI modal (Esc)").click()
        nav("Ask about code")
        page.get_by_label("Code question").fill("How many violations remain?")
        page.get_by_role("button", name="Send question").click()
        expect(page.locator(".chat-turn.assistant").last).to_contain_text(
            "4 findings", timeout=180000
        )
        page.get_by_role("button", name="Close chat").click()
        print("TinyLlama explanation opened from selected finding", flush=True)
    with page.expect_response(lambda r: r.url.endswith("/api/apply-patch")) as res:
        nav("Accept Patch")
    assert res.value.json()["analysis"]["analysis_complete"]
    select(122)
    nav("Reject")
    select(123)
    nav("Skip")
    select(len(source_lines))
    nav("Manual Fix")
    manual = (
        source.replace("077", "63").replace("014", "12")
        + "\n/* MANUAL_FINAL_SENTINEL */\n"
    )
    page.get_by_placeholder("Modify source code...").fill(manual)
    with page.expect_response(lambda r: r.url.endswith("/api/apply-patch")) as res:
        nav("Confirm Manual Fix")
    assert res.value.ok and res.value.json()["modified_code"] == manual, (
        res.value.text()
    )
    nav("Re-analyze Code")
    expect(page.get_by_text("2 Remaining", exact=True)).to_be_visible()
    expect(
        page.locator("div.cursor-pointer").filter(
            has=page.get_by_text("Line 122", exact=True)
        )
    ).to_be_visible()
    expect(page.get_by_text("Rejected · unresolved", exact=True)).to_be_visible()
    expect(page.get_by_text("Skipped · unresolved", exact=True)).to_be_visible()
    select(122)
    select(123)
    nav("Compliance Reports")
    summary = page.locator(".review-summary")
    expect(summary.get_by_text("Findings by category")).to_be_visible()
    for label, value in [
        ("Detected", 4),
        ("Remaining", 2),
        ("Accepted", 1),
        ("Manually fixed", 1),
    ]:
        expect(
            summary.locator(".summary-kpis article")
            .filter(has_text=label)
            .locator("strong")
        ).to_have_text(str(value))
    for label in ("Rejected", "Skipped"):
        expect(
            summary.locator(".count-row").filter(has_text=label).locator("b")
        ).to_have_text("1")
    assert "PDF" not in summary.inner_text()
    if output:
        output.mkdir(exist_ok=True, parents=True)
        summary.screenshot(path=str(output / "review-summary.png"))
    with page.expect_download() as download:
        nav("Download Source ZIP")
    with zipfile.ZipFile(download.value.path()) as archive:
        assert archive.read("long_fixed.c").decode() == manual
    if output:
        download.value.save_as(output / "verified-source.zip")
    print(
        "Accept/reject/skip/manual, verified final source, summary and source ZIP passed",
        flush=True,
    )
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / "project"
        for path, value in [
            (folder / "left" / "same.c", "011"),
            (folder / "right" / "same.c", "022"),
        ]:
            path.parent.mkdir(parents=True)
            path.write_text("int main(void){return " + value + ";}", encoding="utf-8")
        nav("Analysis Engine")
        page.locator("input[webkitdirectory]").set_input_files(folder)
        page.get_by_role("button", name="Analyze Folder", exact=False).click()
        combo = page.get_by_role("combobox")
        combo.select_option(label="right/same.c (1 remaining)")
        page.get_by_text("Rule 7.1", exact=True).first.click()
        page.locator(".misra-selected-line").wait_for()
        with page.expect_response(lambda r: r.url.endswith("/api/apply-patch")) as res:
            nav("Accept Patch")
        assert res.value.json()["modified_code"] == "int main(void){return 18;}"
        combo.select_option(label="left/same.c (1 remaining)")
        page.get_by_text("Rule 7.1", exact=True).first.click()
        page.locator(".misra-selected-line").wait_for()
        nav("Compliance Reports")
        with page.expect_download() as download:
            nav("Download Source ZIP")
        with zipfile.ZipFile(download.value.path()) as archive:
            assert archive.read("left/same_fixed.c") == b"int main(void){return 011;}"
            assert archive.read("right/same_fixed.c") == b"int main(void){return 18;}"
        page.get_by_label("Summary scope").select_option("right/same.c")
        expect(
            page.locator(".summary-kpis article")
            .filter(has_text="Remaining")
            .locator("strong")
        ).to_have_text("0")
    assert not errors, errors
    print(
        "Folder switch, independent state, ZIP paths, scoped summary and browser console passed",
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-ai", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with sync_playwright() as playwright:
        exe = (
            Path(os.environ.get("ProgramFiles", "/"))
            / "Google/Chrome/Application/chrome.exe"
        )
        browser = playwright.chromium.launch(
            headless=True, executable_path=str(exe) if exe.exists() else None
        )
        try:
            walkthrough(
                browser.new_page(
                    viewport={"width": 1600, "height": 1000}, accept_downloads=True
                ),
                args.live_ai,
                args.output,
            )
        finally:
            browser.close()
