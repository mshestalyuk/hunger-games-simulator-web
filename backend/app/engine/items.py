"""Item catalog. Items are plain strings in Participant.inventory."""

# weapon -> (base bonus, skill tag that adds +2)
WEAPONS: dict[str, tuple[int, str | None]] = {
    "bow": (3, "archery"),
    "spear": (2, "spear"),
    "axe": (2, None),
    "knife": (1, "knives"),
}

SUPPLIES = ["water_bottle", "iodine", "food_pack", "first_aid", "rope", "sleeping_bag"]

ALL_ITEMS = list(WEAPONS) + SUPPLIES


def weapon_bonus(inventory: list[str], skills: list[str]) -> int:
    best = 0
    for item in inventory:
        if item in WEAPONS:
            base, skill = WEAPONS[item]
            best = max(best, base + (2 if skill and skill in skills else 0))
    return best


def best_weapon(inventory: list[str]) -> str | None:
    weapons = [i for i in inventory if i in WEAPONS]
    return max(weapons, key=lambda w: WEAPONS[w][0]) if weapons else None


def pretty(item: str) -> str:
    return item.replace("_", " ")
