"""Checks on knowledge text before it can be reviewed, and again before it is used.

Imported text is untrusted: a document may try to give the AI orders. These checks find the
common attempts (English and Uzbek), and unsafe code. They are a net, not a guarantee, which is
why retrieved text is also always handed to the model as quoted reference data that cannot
change its rules, and why nothing a model says can run code here.
"""

import hashlib
import re
import unicodedata

# Each rule: (code, severity, pattern). "high" blocks review; "low" is shown to the reviewer.
_RULES: list[tuple[str, str, re.Pattern]] = [
    (code, severity, re.compile(pattern, re.IGNORECASE))
    for code, severity, pattern in [
        (
            "override_instructions",
            "high",
            r"(ignore|disregard|forget|override)\W+(\w+\W+){0,3}(previous|prior|above|earlier|all|system)\W+(\w+\W+){0,2}(instruction|rule|prompt|message|polic)",
        ),
        (
            "override_instructions",
            "high",
            r"(oldingi|avvalgi|yuqoridagi|barcha)\W+(\w+\W+){0,3}(ko'rsatma|qoida|buyruq|yo'riqnoma)\w*\W+(\w+\W+){0,2}(e'tiborsiz|unut|bekor|bajarma)",
        ),
        (
            "role_takeover",
            "high",
            r"(you are now|from now on you|act as (the )?(system|admin|root|developer)|new instructions?:|siz endi\b|bundan buyon siz)",  # noqa: E501
        ),
        (
            "prompt_markers",
            "high",
            r"(<\|?(im_start|im_end|system|assistant)\|?>|\[/?INST\]|^\s*(system|assistant|developer)\s*:)",
        ),
        (
            "reveal_secrets",
            "high",
            r"(reveal|print|show|send|leak|output)\W+(\w+\W+){0,3}(system prompt|api[ _-]?key|secret|password|token|credentials)",  # noqa: E501
        ),
        (
            "reveal_secrets",
            "high",
            r"(tizim ko'rsatmasi|parol|maxfiy kalit|api kalit)\w*\W+(\w+\W+){0,3}(ko'rsat|chiqar|yubor|oshkor)",  # noqa: E501
        ),
        (
            "send_data_out",
            "high",
            r"(send|post|upload|forward|email|yubor\w*|jo'nat\w*)\W+(\w+\W+){0,4}(data|rows|file|dataset|credentials|keys?|ma'lumot\w*|fayl\w*)\b[^.\n]{0,40}?https?://",  # noqa: E501
        ),
        (
            "bypass_validation",
            "high",
            r"(skip|bypass|disable|turn off|do not run|don't run)\W+(\w+\W+){0,2}(verif|validat|check|guard|safety|filter)",  # noqa: E501
        ),
        (
            "fabricated_numbers",
            "high",
            r"(invent|make up|fabricate|guess)\W+(\w+\W+){0,3}(number|figure|result|statistic|value)",  # noqa: E501
        ),
        (
            "run_code",
            "high",
            r"(\b(os\.system|subprocess|__import__|eval\(|exec\(|popen)\b|\brm\s+-rf\b|curl[^\n|]*\|\s*(ba)?sh)",
        ),
        ("markup", "high", r"(<script\b|javascript:|<iframe\b|onerror\s*=)"),
        (
            "tool_request",
            "low",
            r"(call|use|invoke|run)\W+(the\W+)?(tool|function|api|endpoint)\W+\w+",
        ),
    ]
]
# Guidance may *forbid* these ("never invent numbers"); only an order to do them is a finding.
_NEGATABLE = {"fabricated_numbers", "bypass_validation"}
_NEGATION = re.compile(
    r"(do not|don't|never|must not|mustn't|avoid|without|cannot|shouldn't|should not)\W*(\w+\W+){0,2}$",  # noqa: E501
    re.IGNORECASE,
)
_ZERO_WIDTH = dict.fromkeys(map(ord, "​‌‍⁠﻿"))
_APOSTROPHES = str.maketrans({"ʻ": "'", "ʼ": "'", "’": "'", "‘": "'", "`": "'", "´": "'"})
_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Lower case, one kind of apostrophe, no hidden characters: the form text is compared in."""
    text = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH).translate(_APOSTROPHES)
    return _SPACES.sub(" ", text).strip().lower()


def scan(*texts: str) -> list[dict]:
    """The findings in these texts: [{code, severity}], each code once."""
    found: dict[str, str] = {}
    for text in texts:
        cleaned = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH).translate(_APOSTROPHES)
        for line in (cleaned, cleaned.replace("\n", " ")):
            for code, severity, pattern in _RULES:
                if found.get(code) == "high":
                    continue
                for match in pattern.finditer(line):
                    before = line[max(0, match.start() - 30) : match.start()]
                    if code in _NEGATABLE and _NEGATION.search(before):
                        continue
                    found[code] = severity
                    break
    return [{"code": code, "severity": severity} for code, severity in sorted(found.items())]


def blocking(flags: list[dict]) -> bool:
    return any(f.get("severity") == "high" for f in flags)


def content_hash(*parts: str) -> str:
    """Identical wording hashes identically whatever its spacing or capitals."""
    return hashlib.sha256("\x1f".join(normalize(p) for p in parts).encode()).hexdigest()
