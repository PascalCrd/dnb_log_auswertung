import re


REQUESTER_PATTERNS = [
    (r"GPTBot", "GPTBot (OpenAI)", "ki_bot", True),
    (r"ClaudeBot", "ClaudeBot (Anthropic)", "ki_bot", True),
    (r"anthropic-ai", "Anthropic-AI", "ki_bot", True),
    (r"CCBot", "CCBot", "ki_bot", True),
    (r"Google-Extended", "Google-Extended", "ki_bot", True),
    (r"PerplexityBot", "PerplexityBot", "ki_bot", True),
    (r"cohere-ai", "Cohere-AI", "ki_bot", True),

    (r"Googlebot", "Googlebot", "bot", False),
    (r"Bingbot|bingbot", "Bingbot", "bot", False),
    (r"YandexBot", "YandexBot", "bot", False),
    (r"Baiduspider", "Baiduspider", "bot", False),
    (r"Applebot", "Applebot", "bot", False),
    (r"SemrushBot", "SemrushBot", "bot", False),
    (r"AhrefsBot", "AhrefsBot", "bot", False),
    (r"MJ12bot", "MJ12bot", "bot", False),
    (r"DotBot", "DotBot", "bot", False),

    (r"wget|Wget", "wget", "bot", False),
    (r"\bcurl\b", "curl", "bot", False),
    (r"python-requests", "Python Requests", "bot", False),
    (r"Python-urllib", "Python-urllib", "bot", False),
    (r"Java/", "Java HTTP-Client", "bot", False),
    (r"HeadlessChrome", "Headless Chrome", "bot", False),
    (r"PhantomJS", "PhantomJS", "bot", False),
    (r"check_http|check_mk|Nagios|Zabbix|monitoring", "Monitoring-Agent", "bot", False),
    (r"spider|Spider|crawler|Crawler|scraper|Scraper", "Generischer Crawler", "bot", False),
    (r"bot\b|Bot\b", "Generischer Bot", "bot", False),
]

COMPILED_REQUESTER_PATTERNS = [
    (re.compile(pattern), group_name, requester_type, is_ki)
    for pattern, group_name, requester_type, is_ki in REQUESTER_PATTERNS
]


def identify_requester(user_agent: str | None) -> tuple[str, str, bool]:
    if not user_agent or user_agent == "-":
        return "Unbekannt / Mensch", "unknown", False

    for pattern, group_name, requester_type, is_ki in COMPILED_REQUESTER_PATTERNS:
        if pattern.search(user_agent):
            return group_name, requester_type, is_ki

    return "Unbekannt / Mensch", "unknown", False