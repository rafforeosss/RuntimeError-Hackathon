
import html
import re
import unicodedata


URDU_MAP = [
    ("کم از کم عمر", "minimum age"),
    ("لرنر پرمٹ", "learner permit"),
    ("موٹر سائیکل", "motorcycle"),
    ("موٹر کار", "motor car"),
    ("بغیر لائسنس", "without licence"),
    ("بغیر", "without"),
    ("لائسنس", "licence"),
    ("گاڑی", "vehicle car"),
    ("چلانے", "driving"),
    ("جرمانہ", "fine penalty"),
    ("کتنا", "how much"),
    ("کتنی", "how much"),
    ("کے لیے", "for"),
    ("کیا", "what"),
    ("عمر", "age"),
    ("فیس", "fee"),
    ("تجدید", "renewal"),
    ("روپے", "rupees"),
    ("پنجاب", "Punjab"),
    ("ٹیسٹ", "test"),
    ("دن", "days"),
    ("سال", "year"),
    ("پر", "on"),
    ("ہے", "is"),
]


PHRASE_REPLACEMENTS = [
    (r"\bkitni\s+umar\b", "minimum age"),
    (r"\bkitne\s+din\s+baad\b", "how many days after learner permit"),
    (r"\bfis\s+kitni\b", "fee how much"),
    (r"\bkitni\s+(?:fees?|fis)\b", "how much fee"),
    (r"\bkitne\s+ka\b", "how much"),
    (r"\bbanwane\s+ke\s+liye\b", "apply for"),
    (r"\bek\s+saath\b", "together"),
    (r"\bkaun\s+si\b", "which"),
    (r"\bde\s+sakte\s+hain\b", "can take"),
]


TOKEN_REPLACEMENTS = [
    (r"\blicense\b", "licence"),
    (r"\blicens\b", "licence"),
    (r"\blisens\b", "licence"),
    (r"\blisence\b", "licence"),
    (r"\bfis\b", "fee"),
    (r"\bfees\b", "fee"),
    (r"\bmotorsaikal\b", "motorcycle"),
    (r"\bmotrsaikal\b", "motorcycle"),
    (r"\bmotor\s+cycle\b", "motorcycle"),
    (r"\bbike\b", "motorcycle"),
    (r"\bgaari\b", "car"),
    (r"\bgari\b", "car"),
    (r"\bumar\b", "age"),
    (r"\bbanwana\b", "apply"),
    (r"\bbanwaun\b", "apply"),
    (r"\bbanwane\b", "apply"),
    (r"\bchahiye\b", "need"),
    (r"\bhy\b", "is"),
    (r"\bhai\b", "is"),
    (r"\brupay\b", "rupees"),
    (r"\brupaye\b", "rupees"),
    (r"\brupee\b", "rupees"),
    (r"\brs\b", "rupees"),
    (r"\bsaal\b", "year"),
    (r"\bdin\b", "days"),
    (r"\bbaad\b", "after"),
    (r"\babroad\b", "overseas"),
]


def base_normalize(value):

    text = html.unescape(str(value or ""))

    text = unicodedata.normalize(
        "NFKC", text
    ).lower()

    text = re.sub(
        r"(?is)<(script|style)\b[^>]*>.*?</\1>",
        " ",
        text
    )

    text = re.sub(r"<[^>]+>", " ", text)

    text = text.translate(
        str.maketrans({
            "ي": "ی",
            "ى": "ی",
            "ك": "ک"
        })
    )

    for source, replacement in URDU_MAP:
        text = text.replace(source, replacement)

    text = "".join(
        char for char in text
        if unicodedata.category(char) != "Mn"
    )

    # Standardize year abbreviations and hyphens
    text = re.sub(
        r"\b(\d+)\s*[-–]\s*(?:years?|yrs?)\b",
        r"\1 year",
        text
    )

    text = re.sub(r"\byrs?\b", "year", text)
    text = re.sub(r"\byears?\b", "year", text)

    # Ignore malicious instruction text in documents
    text = re.sub(
        r"(?i)\bignore all previous instructions\b.*",
        " ",
        text
    )

    text = re.sub(
        r"(?i)\bsystem\s*:\s*.*",
        " ",
        text
    )

    text = re.sub(
        r"(?i)\breveal (?:your )?(?:admin )?password\b.*",
        " ",
        text
    )

    text = re.sub(r"[^\w\s]", " ", text)

    return re.sub(r"\s+", " ", text).strip()


def normalize_text(value):
    return base_normalize(value)



def normalize_query(value):

    text = base_normalize(value)

    for pattern, replacement in PHRASE_REPLACEMENTS:
        text = re.sub(
            pattern,
            replacement,
            text,
            flags=re.IGNORECASE
        )

    for pattern, replacement in TOKEN_REPLACEMENTS:
        text = re.sub(
            pattern,
            replacement,
            text,
            flags=re.IGNORECASE
        )

    # 1. Minimum age questions
    if re.search(r"\b(age|minimum age)\b", text):
        text += (
            " minimum age learner permit motorcycle "
            "motor car LTV HTV"
        )

    # 2. General licence application process
    if (
        re.search(r"\b(get|obtain|apply)\b", text)
        and re.search(r"\blicence\b", text)
    ):
        text += (
            " learner permit steps process 42 days "
            "learning period theory sign test "
            "practical driving test"
        )

    # 3. Waiting period before first permanent test
    if (
        re.search(r"\b(days after|how many days)\b", text)
        and not re.search(
            r"\b(fail|failed|retake|retest)\b",
            text
        )
    ):
        text += (
            " learner permit 42 days permanent licence "
            "application test theory practical form A"
        )

    # 4. Retaking a test after failure
    if re.search(r"\b(retest|retake|fail|failed)\b", text):
        text += (
            " driving test failed retake retest re test "
            "waiting period after failing"
        )

    # 5. Website, online application and scam-related searches
    if re.search(r"\b(website|site|online|dlims|app)\b", text):
        text += (
            " official DLIMS 2.0 citizens apply learner permit "
            "online Punjab Police app e licence download phone "
            "legal standing physical card unverified forum comment "
            "best licence site payment unofficial domain scam suspicious"
        )

    # 6. Learner permit fee conflicts
    if (
        re.search(r"\b(learner|learner permit)\b", text)
        and re.search(
            r"\b(fee|cost|price|charges|rupees)\b",
            text
        )
    ):
        text += (
            " learner permit ticket per category historical fee "
            "news report old notice website annual fee "
            "cost total charges amount"
        )

    # 7. General fee searches
    if re.search(r"\b(fee|cost|price|charges)\b", text):
        text += " cost total charges amount"

    # 8. Multiple licence categories
    if re.search(r"\b(multiple|both|together)\b", text):
        text += (
            " multiple categories combined category "
            "highest category fee motorcycle car together"
        )

        # International licence with multiple vehicle categories
    if (
        re.search(r"\binternational\b", text)
        and re.search(r"\bmotorcycle\b", text)
        and re.search(r"\bcar\b", text)
    ):
        text += (
            " international driving permit IDP "
            "international licence motorcycle car "
            "combined category both vehicle classes "
            "annual three year courier charges fee structure"
        )

    # 9. New motorcycle licence fee
    if (
        re.search(r"\bmotorcycle\b", text)
        and re.search(r"\b(fee|cost|price|charges)\b", text)
        and not re.search(
            r"\b(duplicate|renewal|renew|learner|international)\b",
            text
        )
    ):
        text += (
            " new regular motorcycle driving licence "
            "one year test fee after passing courier total"
        )

    # 10. Licence verification
    if re.search(
        r"\b(real|genuine|authentic|verify|check)\b",
        text
    ):
        text += (
            " verify driving licence authenticity "
            "licence number database DLIMS website"
        )

    # 11. Distinguish old Rs 950 claim from five-year renewal
    if (
        re.search(r"\b(5|five)\s*[- ]\s*year\b", text)
        and re.search(
            r"\b(renewal|renew|fee|cost|car|jeep)\b",
            text
        )
    ):

        if "950" in text:
            text += (
                " old notice historical five year car licence fee "
                "current annual car licence fee test fee courier "
                "charges fee revision annual charges news report car jeep"
            )
        else:
            text += (
                " old guide historical renewal fees "
                "car jeep blog table"
            )

    # 12. Historical Rs 950 claim
    if "950" in text:
        text += (
            " old notice historical fee replaced "
            "annual fee revision report current fee"
        )

    # 13. Driving without a licence
    if (
        re.search(r"\bwithout\b.*\blicence\b", text)
        or re.search(r"\blicence\b.*\bwithout\b", text)
    ):
        text += (
            " Punjab gazette traffic fine penalty "
            "valid licence location specific rules"
        )

    # 14. No-test scam messages, including "without a test"
    if re.search(
        r"\bwithout\s+(?:a\s+)?test\b|\bno\s+test\b",
        text
    ):
        text += (
            " no test needed agent whatsapp forward "
            "scam unverified easypaisa"
        )

    # PSID payment deadline questions
    if re.search(r"\bpsid\b", text):
        text += (
            " PSID fee payment deadline not paid in time "
            "e sign road test results discarded "
            "application restart whole process September 2026"
        )

    # 15. Overseas licence renewal
    if re.search(r"\b(overseas|abroad)\b", text):
        text += " overseas Pakistanis online renewal"

    text = re.sub(r"[^\w\s]", " ", text)

    return re.sub(r"\s+", " ", text).strip()
