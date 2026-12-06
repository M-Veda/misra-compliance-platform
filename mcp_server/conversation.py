"""Keep conversational intent separate from source evidence retrieval."""

import re

from .ai_provider import AIUnavailable


def conversational_reply(question, file_name):
    q = re.sub(r"[^\w\s']", " ", question.lower())
    q = " ".join(q.split())
    if re.fullmatch(
        r"(?:hi|hey|hello|good (?:morning|evening|afternoon))(?: there| again)?", q
    ):
        return f"Hi! How can I help with {file_name}?"
    if re.fullmatch(
        r"(?:hi |hello |hey )?(?:how (?:are you|are you doing|is your day(?: going)?|was your day)|how's your day|what's up)",
        q,
    ):
        return "I'm ready to help! What would you like to talk about?"
    if re.fullmatch(
        r"(?:ok |okay |thanks |thank you )?(?:bye|goodbye|bye bye|see you|see you later|talk later|good night)(?: for now)?",
        q,
    ) or re.fullmatch(r"i (?:said|meant|told you)(?: you)? (?:bye|goodbye)", q):
        return "Goodbye! You can return whenever you're ready."
    if re.search(
        r"\b(?:what(?: all)? can you (?:answer|do|help)|what (?:are|r) your (?:capabilities|features)|how can you help|what do you (?:do|know)|what can i ask|help me get started)\b",
        q,
    ) or re.fullmatch(r"(?:help|help me|what about you|who are you)", q):
        return (
            f"I can explain {file_name}, trace functions, count findings and lines, explain MISRA findings, and discuss proposed fixes. "
            "You can also ask general questions; I'll keep answers brief and say when I don't have enough information."
        )
    if re.search(
        r"\b(?:do you have (?:a )?(?:mind|brain|feelings|emotions)|are you (?:alive|human|conscious|sentient))\b",
        q,
    ):
        return "I'm an AI assistant, not a person. I generate responses from your question and the information available to me."
    if re.fullmatch(r"(?:i )?(?:love|like|adore) you(?: so much)?", q):
        return "That's kind of you! I'm here to help."
    if re.search(
        r"\b(?:are you (?:dumb|stupid|crazy)|what are you talking about|that (?:makes no sense|is wrong|was wrong)|you (?:are wrong|misunderstood|didn't understand)|not what i (?:asked|meant))\b",
        q,
    ):
        return "Sorry, my answer missed your point. Which part would you like me to clarify or correct?"
    if re.fullmatch(r"(?:thanks|thank you|thank you so much|thanks a lot|thx)", q):
        return "You're welcome!"
    return None


def asks_about_source(question, source, file_name):
    """Positive source intent; an arbitrary 'about' must never trigger a file overview."""
    q = question.lower()
    if re.search(
        r"\b(?:file|source|code|program|function|variable|patch|finding|violation|misra|rule)s?\b",
        q,
    ):
        return True
    if file_name.lower() in q:
        return True
    # References to real project symbols also count, without requiring 'function'.
    names = set(re.findall(r"\b[a-zA-Z_]\w*\b", source))
    return any(
        re.search(r"\b" + re.escape(name.lower()) + r"\b", q)
        for name in names
        if "_" in name or name == "main"
    )


def complete_sentences(text):
    return [
        m.group().strip()
        for m in re.finditer(r".+?[.!?][\"”']*(?=\s|$)", text.replace("\n", " "))
        if len(m.group().strip()) <= 500
    ]


def general_answer(question, history, provider):
    """No selected finding, file contents, or old code answers enter this prompt."""
    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful conversational assistant. Answer the user's latest message directly, naturally, "
                "and briefly in one or two complete sentences. Respond to social messages socially. "
                "You are a local AI, with no personal experiences, social media activity, or actions outside this chat. "
                "Do not invent errors, files, or analysis results. Do not answer with an example question. "
                "If you cannot answer reliably, say so or ask one clarifying question."
            ),
        }
    ]
    # Only bring in history for an actual follow-up, and only its most recent exchange.
    if re.search(
        r"^(?:and |why[?!.\s]*$|what do you mean|can you explain that|tell me more)",
        question,
        re.I,
    ):
        messages.extend(
            {"role": t.role, "content": t.content[:500]} for t in history[-2:]
        )
    messages.append({"role": "user", "content": question})

    def validate(text):
        if not complete_sentences(text):
            raise ValueError("Answer in one complete sentence.")
        if re.search(
            r"\b(?:switch|default clause|error message|violation|referenced variable)\b|\b\w+\.c\b",
            text,
            re.I,
        ) and not re.search(
            r"\b(?:switch|default|error|violation|variable|code|file|program)\b",
            question,
            re.I,
        ):
            raise ValueError(
                "The user did not ask about source code. Answer only their message."
            )
        if re.search(
            r"(?:latest question|question is asking|based on (?:the )?(?:supplied )?evidence)",
            text,
            re.I,
        ):
            raise ValueError(
                "Answer the user directly; do not describe their question."
            )

    try:
        reply = provider.generate_chat(messages, validate=validate)
        validate(reply)
        return " ".join(complete_sentences(reply)[:2])
    except (AIUnavailable, ValueError):
        return "I couldn't obtain a reliable answer from local TinyLlama. Could you rephrase your question or add a little context?"
