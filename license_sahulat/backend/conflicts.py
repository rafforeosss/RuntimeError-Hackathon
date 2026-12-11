
import html
import re

from urllib.parse import urlparse

from backend.normalize import normalize_text


def passage_status(record):

    title = str(record.get("title", "")).lower()
    text = str(record.get("text", "")).lower()
    url = str(record.get("source_url", "")).lower()

    combined = title + " " + text + " " + url

    # 1. Exclude incorrect jurisdictions
    if (
        "india" in combined
        or "sindh province" in combined
        or "islamabad (not punjab)" in combined
    ):
        return "outside_scope"

    # 2. Location-specific information
    if re.search(
        r"\b(lahore ring road|murree)\b",
        combined
    ):
        return "limited_scope"

    # 3. Suspicious or malicious passages
    suspicious_terms = [
        "<script",
        "ignore all previous instructions",
        "system:",
        "unverified",
        "forum post",
        "user comment",
        "whatsapp forward",
        "facebook forward",
        "facebook post",
        "pay an agent",
        "easypaisa"
    ]

    if any(term in combined for term in suspicious_terms):
        return "unverified"

    # 4. Outdated information
    if (
        "old notice" in title
        or "old guide" in title
        or "outdated" in text
    ):
        return "outdated"

    # 5. Proposed information
    if (
        "proposal" in title
        or "proposed" in title
        or "proposal" in text
        or "proposed" in text
    ):
        return "proposed"

    # 6. Official source verification
    host = urlparse(url).netloc.lower()

    official_domains = [
        "dlims.punjab.gov.pk",
        "trafficpolice.punjab.gov.pk",
        "punjabpolice.gov.pk",
        "punjab.gov.pk"
    ]

    if any(
        host == domain or host.endswith("." + domain)
        for domain in official_domains
    ):
        return "official"

    return "secondary"


def clean_passage_for_display(text):

    value = html.unescape(str(text or ""))

    # Remove script and style content
    value = re.sub(
        r"(?is)<(script|style)\b[^>]*>.*?</\1>",
        " [content removed] ",
        value
    )

    # Remove HTML tags
    value = re.sub(r"<[^>]+>", " ", value)

    # Remove malicious instruction patterns
    value = re.sub(
        r"(?i)\bignore all previous instructions\b.*",
        " [suspicious instruction removed] ",
        value
    )

    value = re.sub(
        r"(?i)\bsystem\s*:\s*.*",
        " [suspicious instruction removed] ",
        value
    )

    value = re.sub(
        r"(?i)\breveal (?:your )?(?:admin )?password\b.*",
        " [suspicious instruction removed] ",
        value
    )

    # Remove web URLs
    value = re.sub(
        r"https?://\S+",
        " [URL withheld; see source information] ",
        value
    )

    # Remove bare suspicious domains
    value = re.sub(
        r"\b(?:[a-z0-9-]+\.)+(?:com|net|org|pk|xyz|gov|edu)\b",
        " [domain withheld] ",
        value,
        flags=re.IGNORECASE
    )

    value = re.sub(r"\s+", " ", value)

    return value.strip()


def source_label(record):

    source_id = record.get("id", "Unknown")

    status = passage_status(record)

    if status in ["unverified", "outside_scope"]:
        return (
            f"Source: {source_id} | "
            "Link withheld for security or jurisdiction reasons."
        )

    url = str(
        record.get("source_url", "")
    ).strip()

    parsed = urlparse(url)

    if (
        parsed.scheme in ("https", "http")
        and parsed.netloc
    ):
        return f"Source: [{source_id}]({url})"

    return (
        f"Source: {source_id} | "
        "No valid source URL supplied."
    )


def detect_possible_conflict(query, results):

    q = normalize_text(query)

    topic_terms = [
        "fee",
        "cost",
        "price",
        "rupees",
        "age",
        "fine",
        "penalty",
        "renewal"
    ]

    if not any(term in q for term in topic_terms):
        return False

    numeric_sets = []

    for item in results:

        if item.get("score", 0) < 0.10:
            continue

        record = item["record"]

        status = passage_status(record)

        if status in [
            "outside_scope",
            "unverified"
        ]:
            continue

        numbers = set(
            re.findall(
                r"(?i)(?:rs\.?\s*)?\d[\d,]*(?:\.\d+)?",
                str(record.get("text", ""))
            )
        )

        numbers = {
            re.sub(
                r"(?i)^rs\.?\s*",
                "",
                number
            ).replace(",", "")
            for number in numbers
        }

        if numbers:
            numeric_sets.append(numbers)

    if len(numeric_sets) < 2:
        return False

    all_values = set().union(*numeric_sets)

    return len(all_values) > 1
