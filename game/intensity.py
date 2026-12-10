# game/intensity.py (owner: Briana :3)
# We currently have bot intensity already implemented this is for round-based intensity where later rounds 
# get harder and the definition of how hard below
#
# Rounds     1             2              3                4                5
# 3         base          base           hard
# 4         base          base           hard             hard 
# 5         base          base           hard          hard w/debuff     very hard
#
# hard: food speed at x1.2, spawn gap x0.85, chance of bad items falling x1.5
# hard with debuff: food speed at x1.2, spawn gap x0.85, chance of bad items falling x1.5, one debuff for the round 
# very hard: food speed at x1.35, spawn gap x0.75, chance of bad items falling x2, debuff and frenzy that arielle made 

import random

TIERS = {
    "base":        {"speed": 1.0,  "gap": 1.0,  "bad": 1.0, "debuff": False, "frenzy_at": 0.5},
    "hard":        {"speed": 1.2,  "gap": 0.85, "bad": 1.5, "debuff": False, "frenzy_at": 0.5},
    "hard_debuff": {"speed": 1.2,  "gap": 0.85, "bad": 1.5, "debuff": True,  "frenzy_at": 0.5},
    "very_hard":   {"speed": 1.35, "gap": 0.75, "bad": 2.0, "debuff": True,  "frenzy_at": 0.3},
}

SCHEDULE = {
    1: ["base"],
    2: ["base", "base"],
    3: ["base", "base", "hard"],
    4: ["base", "base", "hard", "hard"],
    5: ["base", "base", "hard", "hard_debuff", "very_hard"],
}

#Get creative with these debuffs i want to add some other ones so I'll come back to this!

DEBUFFS = {
    "full_bellies": {"name": "Full Bellies", "icon": "🍽️",
                     "description": "Everyone's stuffed. All animals move slower."},
    "sticky_paws":  {"name": "Sticky Paws", "icon": "🍯",
                     "description": "No special abilities this round!"},
}
FULL_BELLIES_SPEED = 0.75 

def get_tier(round_number, total_rounds):
    """Tier name for this round. Anything out of range falls back to base."""
    schedule = SCHEDULE.get(total_rounds)
    if schedule is None or not 1 <= round_number <= len(schedule):
        return "base"
    return schedule[round_number - 1]


def roll_debuff(tier_name):
    """Pick a random debuff for the round, or None if this tier doesn't get one."""
    if not TIERS[tier_name]["debuff"]:
        return None
    return random.choice(list(DEBUFFS))
