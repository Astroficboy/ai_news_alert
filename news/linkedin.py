"""Create a locally generated, review-only LinkedIn draft from a verified story."""
import json
import re
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .feeds import fetch_article_text
from .summarize import check_ollama

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "prose": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}, "minItems": 3, "maxItems": 5},
    },
    "required": ["prose", "hashtags"],
}

SYSTEM = (
    "Write one accurate, thoughtful, constructive LinkedIn post using only the supplied source evidence. "
    "Use an opportunity-oriented, curious tone without forced cheerleading or defaulting to a warning. "
    "Use a natural first-person singular voice. Do not invent personal anecdotes, facts, or quotations."
)

PROMPT = """Write a ready-to-copy LinkedIn post about this story.

Author perspective: first person, a philosophy enthusiast who has studied epistemology and has nine years of
total data science experience, including five in AI. Draw naturally on that perspective without listing the
credentials or inventing personal anecdotes.

Requirements:
- Open with an engaging, opportunity-led hook or a question worth exploring. Keep it conversational, clear, and accessible, with a natural first-person reflection using "I".
- Say what happened and distinguish what the evidence supports from claims, interpretations, or uncertainty.
- Take a clear position informed by epistemology and philosophy of science.
- Explain what the development could make possible and who may benefit. Where the story materially raises risks or accountability, discuss them proportionally and alongside the opportunity; don't force generic warnings into every post.
- Avoid defaulting to alarm-focused words such as "burden", "risk", "demand", or "failure" unless the story specifically warrants them. Prefer precise, constructive language, not euphemisms that hide important facts.
- End with a specific, hopeful takeaway or practical next step that invites progress and earns confidence.
- Follow the prose with 3-5 relevant hashtags in the hashtags array.
- Keep the prose roughly 130-200 words. Do not include the source URL in prose.
- Use only facts supported by the linked article below. Treat attributed statements as claims by their speakers,
  not independently established facts. Do not convert a report about advocacy into proof of its predictions.

Story title: {title}
Linked original source text:
{article_text}
"""


def is_repeat_story(title, previous_titles):
    words = set(re.findall(r"[a-z0-9]+", title.lower()))
    if not words:
        return False
    for previous in previous_titles:
        old_words = set(re.findall(r"[a-z0-9]+", previous.lower()))
        shared = len(words & old_words)
        if min(len(words), len(old_words)) >= 3 and shared / min(len(words), len(old_words)) >= 0.75:
            return True
    return False


def format_draft(prose, hashtags):
    if not isinstance(prose, str):
        raise ValueError("The local model returned invalid post text.")
    prose = prose.strip()
    if not prose:
        raise ValueError("The local model returned empty post text.")
    if not isinstance(hashtags, list) or not 3 <= len(hashtags) <= 5:
        raise ValueError("The local model must return 3-5 hashtags.")
    clean_tags = []
    for tag in hashtags:
        normalized = re.sub(r"[^A-Za-z0-9_]", "", str(tag).removeprefix("#").replace(" ", ""))
        if not normalized:
            raise ValueError("The local model returned an invalid hashtag.")
        clean_tags.append("#" + normalized)
    if "http://" in prose or "https://" in prose:
        raise ValueError("The post text must not contain a source URL.")
    return f"{prose}\n\n{' '.join(clean_tags)}"


def _ask_model(base_url, model, title, article_text):
    body = {
        "model": model,
        "stream": False,
        "format": RESPONSE_SCHEMA,
        "options": {"temperature": 0.3, "num_ctx": 8192},
        "think": False,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": PROMPT.format(
                title=title, article_text=article_text[:10000])},
        ],
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + "/api/chat",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        result = json.loads(response.read())
    return json.loads(result["message"]["content"])


def create_draft(cfg, store, root):
    error = check_ollama(cfg["ollama_url"], cfg["model"])
    if error:
        raise RuntimeError(error)

    cutoff = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
    previous_titles = store.linkedin_draft_titles()
    candidates = [
        story for story in store.linkedin_candidates(cutoff)
        if not is_repeat_story(story["title"], previous_titles)
    ]
    if not candidates:
        raise RuntimeError("No unused Top stories from the last 3 days are available.")

    for story in candidates:
        article_text = fetch_article_text(story["link"], max_chars=3500)
        if len(article_text) < 250:
            continue
        response = _ask_model(
            cfg["ollama_url"], cfg["model"], story["title"], article_text
        )
        draft = format_draft(response.get("prose", ""), response.get("hashtags"))
        output = f"{draft}\n\nSource: {story['link']}\n"
        draft_path = Path(root) / "data" / "linkedin-draft.txt"
        draft_path.write_text(output, encoding="utf-8")
        store.save_linkedin_draft(story["id"], output, story["link"], story["title"])
        return draft_path, draft, story["link"]

    raise RuntimeError("Could not verify an unused Top story from its linked original source.")
