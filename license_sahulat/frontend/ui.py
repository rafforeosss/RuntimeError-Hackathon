
import re
from urllib.parse import urlparse, quote

import gradio as gr

from backend.conflicts import (
    passage_status,
    clean_passage_for_display,
    detect_possible_conflict
)

from backend.security import (
    RateLimiter,
    sanitize_user_input,
    contains_prompt_injection,
    contains_personal_data,
    redact_personal_data,
    is_outside_punjab_scope
)


REFUSAL = (
    "Maazrat! Yeh maloomat official record mein nahi mili. "
    "Baraye meharbani DLIMS ya qareebi licence centre se tasdeeq karein."
)

rate_limiter = RateLimiter(20, 60)


def md_escape(value):

    return re.sub(
        r"([\\`*_{}\[\]()#+.!|>])",
        r"\\\1",
        str(value)
    )


def source_cards(results):

    lines = ["### Retrieved sources — Top 3"]

    if not results:
        return "No matching sources."

    for rank, item in enumerate(results, start=1):

        record = item["record"]

        source_id = record["id"]
        title = md_escape(record["title"])

        score = item["score"]

        status = passage_status(record)

        url = str(record.get("source_url", "")).strip()
        parsed = urlparse(url)

        safe_url = (
            parsed.scheme in ("https", "http")
            and bool(parsed.netloc)
            and status not in ["unverified", "outside_scope"]
        )

        if safe_url:

            link = (
                f"[Open source]("
                f"{quote(url, safe=':/?&=%#.-_~')})"
            )

        else:

            link = "Link withheld / unavailable"

        lines.extend([
            "",
            f"**{rank}. {title}**",
            f"- Passage ID: `{source_id}`",
            f"- Similarity score: `{score:.4f}`",
            f"- Source status: `{status}`",
            f"- {link}"
        ])

    return "\n".join(lines)


def build_answer(query, retriever):

    results = retriever.search(
        query,
        top_k=3
    )

    cards = source_cards(results)

    if not results:
        return REFUSAL, cards

    threshold = getattr(
        retriever,
        "min_score",
        0.42
    )

    # Never use another jurisdiction or suspicious
    # documents as authoritative answer material.
    usable = [
        item for item in results
        if passage_status(item["record"])
        not in ["outside_scope", "unverified"]
    ]

    if not usable or usable[0]["score"] < threshold:

        return REFUSAL, (
            "**Confidence too low.** "
            "The closest matches are displayed for transparency, "
            "but they were not used to answer."
            "\n\n" + cards
        )

    lines = [
        "### Information from the knowledge base"
    ]

    if detect_possible_conflict(query, results):

        lines.extend([
            "",
            "**<escape>WARNING:</escape> Conflicting information found.**",
            "Different passages contain different figures or details. "
            "Check the source dates and issuing authority."
        ])

    for item in usable:

        record = item["record"]

        status = passage_status(record)

        lines.extend([
            "",
            f"**{record['title']} — {record['id']}**",
            clean_passage_for_display(record["text"])
        ])

        if status == "official":
            lines.append("Source classification: Official domain.")

        elif status == "proposed":
            lines.append(
                "WARNING: Proposed information, not confirmed enacted law."
            )

        elif status == "outdated":
            lines.append(
                "WARNING: This information is marked outdated."
            )

        elif status == "limited_scope":
            lines.append(
                "WARNING: This information applies only to the named location."
            )

        else:
            lines.append(
                "Source classification: Secondary information. "
                "Verify with DLIMS."
            )

        lines.append(
            "Last updated: " + str(record["last_updated"])
        )

    if any(
        passage_status(item["record"]) == "unverified"
        for item in results
    ):

        lines.extend([
            "",
            "**Security warning:** A suspicious or unverified passage "
            "was detected and withheld. Do not follow its payment "
            "instructions or links."
        ])

    if any(
        passage_status(item["record"]) == "outside_scope"
        for item in results
    ):

        lines.extend([
            "",
            "**Jurisdiction warning:** Some matching passages "
            "belong to another jurisdiction and were excluded."
        ])

    return "\n".join(lines), cards


def build_ui(retriever, mode_label="Multilingual E5"):

    def respond(message, history, request: gr.Request):

        history = history or []

        try:

            cleaned = sanitize_user_input(message)

            if not cleaned:
                return history, "", ""

            session_id = (
                getattr(request, "session_hash", None)
                or "local-session"
            )

            if not rate_limiter.allow(session_id):

                answer = "Too many requests. Please wait and try again."
                cards = ""

            elif contains_personal_data(cleaned):

                answer = (
                    "For your privacy, do not share your CNIC "
                    "or phone number here.\n\n" + REFUSAL
                )

                cards = "No search performed to protect your privacy."

            elif contains_prompt_injection(cleaned):

                answer = REFUSAL
                cards = "Instructions attempting to override system rules were rejected."

            elif is_outside_punjab_scope(cleaned):

                answer = REFUSAL
                cards = "This assistant only covers Punjab, Pakistan."

            else:

                answer, cards = build_answer(
                    cleaned,
                    retriever
                )

            display_query = redact_personal_data(cleaned)

        except ValueError as exc:

            answer = str(exc)
            cards = ""
            display_query = ""

        except Exception:

            # Never log raw user input or PII.
            import logging
            logging.error("Chat processing failed.")
            answer = "An error occurred. Please try again."
            cards = ""
            display_query = ""

        history = history + [
            {
                "role": "user",
                "content": display_query
            },
            {
                "role": "assistant",
                "content": answer
            }
        ]

        return history, "", cards

    with gr.Blocks(
        title="License Sahulat",
        theme=gr.themes.Soft()
    ) as demo:

        gr.Markdown(
            """
            # License Sahulat 🚗
            ### Your Punjab Driving Licence Guide

            Ask questions in English, Urdu or Roman Urdu.

            Answers are retrieved from the official knowledge dataset.
            """
        )

        gr.Markdown(
            f"**Search engine:** {mode_label}"
        )

        chatbot = gr.Chatbot(
            label="License Assistant",
            height=430,
            render_markdown=True
        )

        source_panel = gr.Markdown(
            "### Sources\nSources will appear here after your question."
        )

        with gr.Row():

            message = gr.Textbox(
                label="Your question",
                placeholder="Example: learner permit ki fees kitni hain?",
                lines=2,
                max_lines=3,
                scale=5
            )

            send = gr.Button(
                "Send",
                variant="primary"
            )

        send.click(
            respond,
            inputs=[message, chatbot],
            outputs=[chatbot, message, source_panel]
        )

        message.submit(
            respond,
            inputs=[message, chatbot],
            outputs=[chatbot, message, source_panel]
        )

        gr.Markdown(
            "Privacy notice: Never enter CNIC, phone numbers or passwords."
        )

    return demo
