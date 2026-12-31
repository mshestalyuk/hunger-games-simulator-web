"""The skill vocabulary. Events grant bonuses for these tags, and the bio profilers
may only assign tags from this list (anything else is dropped)."""

SKILLS: dict[str, str] = {
    "archery": "shooting bows",
    "knives": "knife fighting or throwing",
    "spear": "spears, javelins, fishing spears",
    "fighting": "hand-to-hand combat, martial arts, brawling",
    "running": "speed and endurance",
    "swimming": "swimming and staying afloat",
    "climbing": "climbing trees, rocks, buildings",
    "camouflage": "hiding, blending in, moving unseen",
    "tracking": "following trails, reading terrain, finding water",
    "hunting": "hunting animals for food",
    "trapping": "setting snares and traps",
    "foraging": "finding edible plants and roots",
    "botany": "knowing which plants and berries are safe",
    "medicine": "first aid, treating wounds and illness",
    "navigation": "orientation, maps, finding the way",
    "cold_resistance": "used to cold climates",
    "persuasion": "talking people into or out of things",
}
