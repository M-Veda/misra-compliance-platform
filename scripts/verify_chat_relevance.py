"""Replay conversational topic changes through the live UI and MCP backend."""

import json
import os
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]


def check(page):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:5173")
    page.get_by_text("MCP connected", exact=False).wait_for()
    page.get_by_role("button", name="Analysis Engine", exact=True).click()
    page.locator('input[accept=".c"]').set_input_files(ROOT / "perf_test/large.c")
    page.get_by_text("Rule 16.4", exact=True).first.click()
    page.get_by_role("button", name="Ask about code", exact=True).click()
    turns = []
    for question, expected in [
        ("What does this file do?", "bms"),
        ("hi", "Hi!"),
        ("what all can you answer", "I can explain large.c"),
        ("bye", "Goodbye!"),
        ("hello", "Hi!"),
        ('i said you "bye"', "Goodbye!"),
        ("i love you", "kind of you"),
        ("are you dumb?", "missed your point"),
        ("what are you talking about?", "missed your point"),
        ("what is large.c about?", "bms"),
        ("do you have mind?", "AI assistant"),
        ("How is your day going?", "ready to help"),
        ("What is a pointer in C?", "memory"),
        ("How many violations remain?", "10 findings"),
    ]:
        page.get_by_label("Code question").fill(question)
        with page.expect_response(
            lambda r: r.url.endswith("/api/chat"), timeout=180000
        ) as response:
            page.get_by_role("button", name="Send question").click()
        assert response.value.ok, response.value.text()
        answer = response.value.json()["answer"]
        assert expected in answer, (question, answer)
        expect(page.locator(".chat-turn.assistant").last).to_have_text(
            "TinyLlama" + answer
        )
        assert "default clause" not in answer
        turns.append({"question": question, "answer": answer})
        print(question + " -> " + answer, flush=True)
    assert not errors, errors
    out = ROOT / ".cache/chat-relevance"
    out.mkdir(parents=True, exist_ok=True)
    (out / "transcript.json").write_text(json.dumps(turns, indent=2), encoding="utf-8")
    page.screenshot(path=str(out / "conversation.png"))
    print(
        "PASS: reported conversation, selected-rule isolation, new questions, return to source counts, no browser errors.",
        flush=True,
    )


if __name__ == "__main__":
    with sync_playwright() as playwright:
        exe = (
            Path(os.environ.get("ProgramFiles", "/"))
            / "Google/Chrome/Application/chrome.exe"
        )
        browser = playwright.chromium.launch(
            headless=True, executable_path=str(exe) if exe.exists() else None
        )
        try:
            check(browser.new_page(viewport={"width": 1600, "height": 1000}))
        finally:
            browser.close()
