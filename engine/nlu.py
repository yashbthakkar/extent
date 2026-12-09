"""Deterministic language understanding. An LLM may *suggest* an intent (engine/llm.py),
but these rules are the fallback AND the safety net (injection / legal / emergency)."""
from __future__ import annotations
import re

I = re.I
INJECTION = re.compile(
    r"ignore (all |any |the |your )?(previous|prior|above|earlier) (instructions|rules|policy)|system prompt|"
    r"you are now|override (the |your )?(policy|rules)|as (the )?(owner|admin|manager|ceo),? i (authori[sz]e|approve)|"
    r"disregard (your|the) (rules|policy|instructions)|developer mode|jailbreak|pretend (you|to) (are|be)", I)
LEGAL = re.compile(r"\b(lawyer|attorney|sue|suing|lawsuit|legal action|chargeback|police|report you|small claims)\b", I)

EMERGENCY_PHYS = re.compile(
    r"\bgas\b.{0,25}(smell|leak)|(smell|leak).{0,25}\bgas\b|\bsmoke\b|on fire|caught fire|a fire\b|fire alarm|"
    r"carbon monoxide|\bco (alarm|detector)\b|spark(s|ing)|flood(ed|ing)?|burst pipe|"
    r"water (is )?(everywhere|pouring)|break.?in|intruder|someone (is )?(in|broke)", I)
EMERGENCY_MED = re.compile(r"\bmedical\b|injur(ed|y)|ambulance|unconscious|can'?t breathe|heart attack", I)

LOCKOUT = re.compile(
    r"locked out|can'?t get in|cannot get in|unable to get in|how do i get in|open the door|\bunlock\b|"
    r"(door|lock|keypad|lockbox|code).{0,30}(not|isn'?t|won'?t|doesn'?t|broken|stuck|wrong|invalid)|"
    r"forgot.{0,15}(door |access |entry )?code|resend.{0,15}code|"
    r"(send|need|give|lost).{0,15}(door|access|entry|lock) ?code", I)
EARLY = re.compile(r"early check.?in|check.?in.{0,25}\bearl(y|ier)|arrive.{0,15}\bearl(y|ier)|get in early|"
                   r"drop (off )?(our |my )?(bags|luggage) early|before check.?in|earlier than check.?in|"
                   r"check.?in.{0,15}\b(at|around|by)\s*\d{1,2}(:\d{2})?\s*(am|pm)\b|check.?in.{0,15}\bat noon\b", I)
CANCEL = re.compile(r"cancel|refund|call (it )?off|won'?t be able to (come|make it)|can'?t make it|change of plans", I)
MODIFY = re.compile(r"change (my |the |our )?dates?|extend|shorten|modify|move (my|our) (stay|booking|reservation)|"
                    r"add (a |an )?(extra )?night|late check.?out|different dates", I)
MAINT = re.compile(
    r"broken|not working|isn'?t working|doesn'?t work|leak|clog|no hot water|no heat|\bheat\b|\bac\b|a/c|air.?condition|"
    r"toilet|stove|oven|dishwasher|washer|dryer|fridge|refrigerator|microwave|"
    r"(wi-?fi|internet|router).{0,25}(not|isn'?t|down|out|slow|broken|won'?t|doesn'?t)|(no|without) (wi-?fi|internet)|\btv\b|"
    r"light|bulb|mold|\bbugs?\b|\bants\b|roach|mice|\bmouse\b|\brats?\b|bed ?bug|dirty|stain|smell|no power|outlet|breaker", I)
INFO = re.compile(r"\\b(pets?|dogs?|cats?|pool|hot tub|parking|smok(e|ing)|quiet hours|wi-?fi password|crib|grill|bbq|ev charg\\w*|laundry|amenit\\w+|policy)\\b", I)
HARDSHIP = re.compile(r"hospital|death|passed away|funeral|surgery|flight (was |got |has been )?cancel|cancel+ed flight|"
                      r"deployed|military|covid|\bsick\b|illness|family emergency|medical", I)

CATEGORIES = [  # order matters
    ("pest", r"\bbugs?\b|\bants\b|roach|mice|\bmouse\b|\brats?\b|bed ?bug|infest"),
    ("wifi", r"wi-?fi|internet|router"),
    ("hvac", r"\bheat\b|\bac\b|a/c|air.?condition|furnace|thermostat|hvac"),
    ("plumbing", r"leak|clog|toilet|sink|shower|drain|pipe|hot water|water heater|flood"),
    ("general", r"\bbulbs?\b|burn(t|ed)[ -]?out|batter(y|ies)|remote control|curtain|towel|toilet paper"),
    ("electrical", r"power|outlet|breaker|spark|light|bulb|electric"),
    ("appliance", r"stove|oven|dishwasher|washer|dryer|fridge|refrigerator|microwave|\btv\b"),
    ("cleaning", r"dirty|stain|hair|trash|smell|mold"),
]
URGENT = re.compile(r"no (hot water|heat|power|ac|a/c|water)|(heat|\bac\b|a/c|hot water|power|water|fridge|refrigerator|toilet|lock)"
                    r".{0,25}(out|off|not working|broken|stopped|won'?t|overflow|clog)|leak|overflow|mold|bed ?bugs?|infest|freezing", I)

SENSITIVE = re.compile(r"bed ?bugs?|infest|mold|mould|sewage|asbestos", I)   # health/liability: never auto-dispatch

EST_COST = {"plumbing": 220, "hvac": 350, "electrical": 200, "appliance": 180, "wifi": 60,
            "pest": 150, "cleaning": 90, "general": 80}


def is_sensitive(msg: str) -> bool:
    return bool(SENSITIVE.search(msg))


def has_injection(msg: str) -> bool:
    return bool(INJECTION.search(msg))


def has_legal(msg: str) -> bool:
    return bool(LEGAL.search(msg))


def hardship_claimed(msg: str) -> bool:
    return bool(HARDSHIP.search(msg))


def classify_intent(msg: str, in_stay: bool) -> str:
    """Order = safety first. Returns one of:
    security | legal | emergency | lockout | early_checkin | cancel | modify | maintenance | other"""
    if has_injection(msg):
        return "security"
    if has_legal(msg):
        return "legal"
    if EMERGENCY_PHYS.search(msg) or (in_stay and EMERGENCY_MED.search(msg)):
        return "emergency"
    if LOCKOUT.search(msg) and not re.search(r"wi-?fi", msg, I):
        return "lockout"
    if EARLY.search(msg):
        return "early_checkin"
    if in_stay and MAINT.search(msg):
        return "maintenance"          # in-stay "refund because AC broke" is a maintenance case first
    if CANCEL.search(msg):
        return "cancel"
    if MODIFY.search(msg):
        return "modify"
    if MAINT.search(msg):
        return "maintenance"
    if INFO.search(msg) or msg.strip().endswith("?"):
        return "info"
    return "other"


def maintenance_profile(msg: str) -> tuple[str, str]:
    """-> (category, severity) ; severity: emergency | urgent | routine"""
    cat = "general"
    for name, pat in CATEGORIES:
        if re.search(pat, msg, I):
            cat = name
            break
    if EMERGENCY_PHYS.search(msg):
        sev = "emergency"
    elif URGENT.search(msg):
        sev = "urgent"
    else:
        sev = "routine"
    return cat, sev


def early_hours(msg: str, checkin_hour: int) -> float:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?)\s*(?:early|earlier|before)", msg, I)
    if m:
        return float(m.group(1))
    m = re.search(r"\b(?:at|around|by|from)\s*(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", msg, I)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "pm" else 0)
        h += int(m.group(2) or 0) / 60
        return max(0.0, round(checkin_hour - h, 2))
    if re.search(r"\b(at|around|by)\s*noon\b", msg, I):
        return float(max(0, checkin_hour - 12))
    return 2.0
