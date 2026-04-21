"""
Sensitive topic keywords — anything a person with government/military/diplomatic
insider access could know before public announcement.
"""

MILITARY_GEOPOLITICAL = [
    "iran", "israel", "russia", "ukraine", "china", "taiwan", "nato",
    "ceasefire", "airstrike", "air strike", "invasion", "nuclear",
    "troops", "military", "war", "peace deal", "hostage", "strike",
    "missile", "bomb", "attack", "siege", "occupation", "withdrawal",
    "sanction", "sanctions", "embargo", "blockade", "proxy", "hamas",
    "hezbollah", "houthi", "wagner", "north korea", "south korea",
    "pakistan", "india border", "strait", "south china sea",
]

TRADE_ECONOMIC_POLICY = [
    "tariff", "tariffs", "trade deal", "trade war", "trade agreement",
    "import", "export", "deficit", "usmca", "wto", "free trade",
    "steel", "aluminum", "semiconductor", "chip ban", "huawei",
    "tiktok", "bytedance", "export control",
]

EXECUTIVE_DIPLOMATIC = [
    "executive order", "pardon", "pardon ", "fired", "resign", "resignation",
    "cabinet", "appoint", "appointed", "nomination", "fda approval",
    "fda ban", "epa", "sec ruling", "ftc", "doj", "fbi director",
    "cia", "national security", "state department", "treaty", "accord",
    "summit", "negotiation", "agreement", "deal signed", "talks",
    "diplomatic", "ambassador",
]

FINANCIAL_ECONOMIC = [
    "federal reserve", "fed rate", "interest rate", "rate cut", "rate hike",
    "inflation", "recession", "gdp", "jobs report", "unemployment",
    "debt ceiling", "budget", "default", "credit rating", "treasury",
    "bail out", "bailout", "bank failure", "fdic",
]

ENERGY_COMMODITIES = [
    "opec", "oil price", "oil production", "gas price", "pipeline",
    "lng", "energy crisis", "strategic reserve",
]

POLITICAL_LEGAL = [
    "supreme court", "indicted", "indictment", "arrested", "impeach",
    "election", "midterm", "speaker", "filibuster", "vote",
    "legislation", "bill passed", "senate vote", "house vote",
]

# All keywords combined — used for fast title matching
ALL_KEYWORDS: dict[str, str] = {}
for _kw in MILITARY_GEOPOLITICAL:
    ALL_KEYWORDS[_kw] = "military/geopolitical"
for _kw in TRADE_ECONOMIC_POLICY:
    ALL_KEYWORDS[_kw] = "trade/economic policy"
for _kw in EXECUTIVE_DIPLOMATIC:
    ALL_KEYWORDS[_kw] = "executive/diplomatic"
for _kw in FINANCIAL_ECONOMIC:
    ALL_KEYWORDS[_kw] = "financial/economic"
for _kw in ENERGY_COMMODITIES:
    ALL_KEYWORDS[_kw] = "energy/commodities"
for _kw in POLITICAL_LEGAL:
    ALL_KEYWORDS[_kw] = "political/legal"


def classify_title(title: str) -> tuple[bool, str, list[str]]:
    """
    Returns (is_sensitive, category, matched_keywords).
    A market title is sensitive if it matches any keyword.
    """
    lower = title.lower()
    matches = []
    category = "uncategorized"
    for kw, cat in ALL_KEYWORDS.items():
        if kw in lower:
            matches.append(kw)
            category = cat
    return bool(matches), category, matches
