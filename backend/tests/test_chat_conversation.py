from pathlib import Path
from unittest.mock import Mock
import pytest

from backend.models.workflow import ChatInput, ChatTurn
from mcp_server.code_context import answer_question
from mcp_server.chat_facts import file_facts, answer_fact


def test_reported_conversation_preserves_exact_counts_and_changes_topic():
    source = (Path(__file__).resolve().parents[2] / "perf_test/small.c").read_text()
    facts = file_facts(source, "small.c")
    history = []
    questions = [
        ("how many violations are detected?", "10 findings"),
        ("how many are required", "7 of the 10"),
        ("how many are found to be required violations among 10", "7 of the 10"),
        ("and advisory?", "3 of the 10"),
        ("how many lines of code?", f"{len(source.splitlines())} total lines"),
        (
            "how many lines of code in small.c file?",
            f"{len(source.splitlines())} total lines",
        ),
        (
            "how many total lines of code does small.c file contain?",
            f"{len(source.splitlines())} total lines",
        ),
        ("hi", "Hi!"),
    ]
    provider = Mock()
    select = Mock()
    for question, expected in questions:
        reply = answer_question(
            ChatInput(
                source_code=source,
                file_name="small.c",
                question=question,
                history=history[-8:],
            ),
            provider,
            select,
        )
        assert expected in reply
        history.extend(
            [
                ChatTurn(role="user", content=question),
                ChatTurn(role="assistant", content=reply),
            ]
        )
    provider.generate_chat.assert_not_called()
    select.assert_not_called()
    assert facts["severity"] == {"Required": 7, "Advisory": 3}


def test_line_metrics_preserve_literals_comments_and_blank_lines():
    source = '/* header\n comment */\n\nchar *url = "http://example";\nint main(void){return 0;}\n'
    facts = file_facts(source, "sample.c")
    assert facts["total_lines"] == 5
    assert facts["blank_lines"] == 1
    assert facts["nonblank_lines"] == 4
    assert facts["code_lines"] == 2
    assert "5 total lines" in answer_fact("how many lines of code?", [], facts)
    history = [ChatTurn(role="user", content="how many lines of code?")]
    assert "1 blank lines" in answer_fact("and blank?", history, facts)
    assert answer_fact("Why are advisory findings important?", [], facts) is None


def test_counts_use_current_source_not_submitted_or_historical_totals():
    args = ChatInput(
        source_code="int main(void){return 0;}",
        file_name="a.c",
        question="How many violations remain?",
        history=[ChatTurn(role="assistant", content="There are 999 violations.")],
    )
    assert "0 findings" in answer_question(args, Mock(), Mock())


@pytest.mark.parametrize(
    "question,expected",
    [
        ("what all can you answer", "I can explain"),
        ("How can you help me?", "I can explain"),
        ("bye", "Goodbye!"),
        ('i said you "bye"', "Goodbye!"),
        ("See you later!", "Goodbye!"),
        ("hello", "Hi!"),
        ("i love you", "kind of you"),
        ("are you dumb?", "missed your point"),
        ("what are you talking about?", "missed your point"),
        ("do you have mind?", "AI assistant"),
        ("Do you have a brain?", "AI assistant"),
        ("How is your day going?", "ready to help"),
        ("That is not what I asked", "missed your point"),
    ],
)
def test_social_questions_do_not_receive_source_or_selected_finding(question, expected):
    from backend.services.analysis import analyze

    source = "int main(void){switch(1){case 1: break;}return 0;}"
    scan = analyze(source, "large.c", False)
    provider = Mock()
    select = Mock()
    args = ChatInput(
        source_code=source,
        file_name="large.c",
        question=question,
        violations=scan.violations,
        selected_rule="16.4",
        history=[
            ChatTurn(
                role="assistant", content="The switch is missing a default clause."
            )
        ],
    )
    reply = answer_question(args, provider, select)
    assert expected in reply
    assert "switch" not in reply and "default" not in reply
    provider.generate_chat.assert_not_called()
    select.assert_not_called()


def test_unseen_general_question_uses_conversation_not_source_prompt():
    provider = Mock()
    provider.generate_chat.return_value = "A rainbow forms when sunlight is refracted and reflected inside water droplets."
    args = ChatInput(
        source_code="int secret_project_function(void){return 077;}",
        question="Why do rainbows form?",
        selected_rule="7.1",
        history=[
            ChatTurn(role="user", content="Explain this code."),
            ChatTurn(
                role="assistant", content="The selected switch has no default clause."
            ),
        ],
    )
    answer = answer_question(args, provider, Mock())
    assert answer.startswith("A rainbow")
    prompt = str(provider.generate_chat.call_args.args[0])
    assert "secret_project_function" not in prompt
    assert "077" not in prompt and "7.1" not in prompt
    assert "Why do rainbows form?" in prompt
    assert "default clause" not in prompt


def test_valid_long_answer_is_shortened_without_discarding_useful_content():
    provider = Mock()
    provider.generate_chat.return_value = "A pointer holds a memory address. It can refer to an object. It has a type. Here is another detail. A trailing fragment"
    reply = answer_question(
        ChatInput(
            source_code="int main(void){return 0;}", question="What is a pointer in C?"
        ),
        provider,
        Mock(),
    )
    assert reply == "A pointer holds a memory address. It can refer to an object."


def test_irrelevant_general_model_answer_is_not_displayed():
    provider = Mock()
    provider.generate_chat.return_value = (
        "The error message indicates a missing default clause."
    )
    reply = answer_question(
        ChatInput(
            source_code="int main(void){return 0;}", question="Tell me a short joke."
        ),
        provider,
        Mock(),
    )
    assert "default" not in reply
    assert "reliable answer" in reply


@pytest.mark.parametrize(
    "answer,lines",
    [
        ("The nonexistent_sensor_value is initialized here.", [1]),
        ("The voltage is stored in sensor_voltage.", [999]),
    ],
)
def test_source_answers_reject_invented_symbols_or_evidence(answer, lines):
    from mcp_server.code_context import GroundedReply

    provider = Mock()
    provider.generate_chat.return_value = GroundedReply(
        answer=answer, evidence_lines=lines
    )
    args = ChatInput(
        source_code="int sensor_voltage = 12;", question="Tell me about sensor_voltage."
    )
    reply = answer_question(args, provider, Mock())
    assert "couldn't verify" in reply


def test_supported_source_answer_uses_selected_excerpt():
    from mcp_server.code_context import GroundedReply

    provider = Mock()
    provider.generate_chat.return_value = GroundedReply(
        answer="sensor_voltage is initialized to 12.", evidence_lines=[1]
    )
    args = ChatInput(
        source_code="int sensor_voltage = 12;", question="Tell me about sensor_voltage."
    )
    assert (
        answer_question(args, provider, Mock())
        == "sensor_voltage is initialized to 12."
    )


def test_variable_explanation_uses_actual_declaration_without_inventing_physics():
    provider = Mock()
    reply = answer_question(
        ChatInput(
            source_code="int sensor_voltage = 12;", question="Explain sensor_voltage."
        ),
        provider,
        Mock(),
    )
    assert reply == "sensor_voltage is declared as int and initialized to 12 (line 1)."
    provider.generate_chat.assert_not_called()
