"""
Watchlist of companies whose insider trades are relevant to government/policy insider signals.
Keyed by zero-padded 10-digit CIK as returned by SEC EDGAR.
"""

WATCHLIST: dict[str, dict] = {
    # --- Oil & Gas (Iran, OPEC, sanctions, pipeline policy) ---
    "0000034088": {"ticker": "XOM",  "name": "ExxonMobil",           "sector": "oil"},
    "0000093410": {"ticker": "CVX",  "name": "Chevron",              "sector": "oil"},
    "0000797468": {"ticker": "OXY",  "name": "Occidental Petroleum", "sector": "oil"},
    "0001163165": {"ticker": "COP",  "name": "ConocoPhillips",       "sector": "oil"},
    "0000087347": {"ticker": "SLB",  "name": "SLB",                  "sector": "oil"},
    "0000045012": {"ticker": "HAL",  "name": "Halliburton",          "sector": "oil"},
    "0000101778": {"ticker": "MRO",  "name": "Marathon Oil",         "sector": "oil"},
    "0001090012": {"ticker": "DVN",  "name": "Devon Energy",         "sector": "oil"},
    "0000808362": {"ticker": "BKR",  "name": "Baker Hughes",         "sector": "oil"},
    "0001534992": {"ticker": "PSX",  "name": "Phillips 66",          "sector": "oil"},
    "0001035002": {"ticker": "VLO",  "name": "Valero Energy",        "sector": "oil"},
    "0000821189": {"ticker": "EOG",  "name": "EOG Resources",        "sector": "oil"},
    "0001539838": {"ticker": "FANG", "name": "Diamondback Energy",   "sector": "oil"},
    "0000006769": {"ticker": "APA",  "name": "APA Corp",             "sector": "oil"},
    "0001070858": {"ticker": "CXO",  "name": "Callon Petroleum",     "sector": "oil"},

    # --- Defense (military strikes, arms deals, NATO, Ukraine aid) ---
    "0000936468": {"ticker": "LMT",  "name": "Lockheed Martin",      "sector": "defense"},
    "0000101829": {"ticker": "RTX",  "name": "RTX Corp",             "sector": "defense"},
    "0001133421": {"ticker": "NOC",  "name": "Northrop Grumman",     "sector": "defense"},
    "0000040533": {"ticker": "GD",   "name": "General Dynamics",     "sector": "defense"},
    "0000012927": {"ticker": "BA",   "name": "Boeing",               "sector": "defense"},
    "0001501585": {"ticker": "HII",  "name": "Huntington Ingalls",   "sector": "defense"},
    "0000202058": {"ticker": "LHX",  "name": "L3Harris Technologies","sector": "defense"},
    "0001336920": {"ticker": "LDOS", "name": "Leidos",               "sector": "defense"},
    "0000216346": {"ticker": "CACI", "name": "CACI International",   "sector": "defense"},

    # --- Finance (tariffs, trade war, Fed, sanctions) ---
    "0000019617": {"ticker": "JPM",  "name": "JPMorgan Chase",       "sector": "finance"},
    "0000886982": {"ticker": "GS",   "name": "Goldman Sachs",        "sector": "finance"},
    "0000895421": {"ticker": "MS",   "name": "Morgan Stanley",       "sector": "finance"},
    "0000070858": {"ticker": "BAC",  "name": "Bank of America",      "sector": "finance"},
    "0000831001": {"ticker": "C",    "name": "Citigroup",            "sector": "finance"},

    # --- Pharma (drug pricing EOs, FDA approvals/bans) ---
    "0000078003": {"ticker": "PFE",  "name": "Pfizer",               "sector": "pharma"},
    "0000200406": {"ticker": "JNJ",  "name": "Johnson & Johnson",    "sector": "pharma"},
    "0001682852": {"ticker": "MRNA", "name": "Moderna",              "sector": "pharma"},
    "0001551152": {"ticker": "ABBV", "name": "AbbVie",               "sector": "pharma"},
    "0000059478": {"ticker": "LLY",  "name": "Eli Lilly",            "sector": "pharma"},
    "0000310158": {"ticker": "AMGN", "name": "Amgen",                "sector": "pharma"},

    # --- Tech (chip export controls, TikTok, Huawei, AI regulation) ---
    "0000320193": {"ticker": "AAPL", "name": "Apple",                "sector": "tech"},
    "0001045810": {"ticker": "NVDA", "name": "NVIDIA",               "sector": "tech"},
    "0000789019": {"ticker": "MSFT", "name": "Microsoft",            "sector": "tech"},
}

# Normalize CIK to 10-digit zero-padded string
def normalize_cik(cik: str) -> str:
    return str(cik).lstrip("0").zfill(10)

WATCHLIST_BY_TICKER = {v["ticker"]: k for k, v in WATCHLIST.items()}

def lookup_cik(cik: str) -> dict | None:
    return WATCHLIST.get(normalize_cik(cik))
