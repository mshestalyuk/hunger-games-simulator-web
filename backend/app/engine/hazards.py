"""Arena-wide hazards. Arena.hazards holds keys from HAZARDS."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Hazard:
    announce: str
    stat: str  # stat used for the survival check
    difficulty: int
    skills: tuple[str, ...]  # skill tags that help
    damage: tuple[int, int]
    death_cause: str


HAZARDS: dict[str, Hazard] = {
    "wildfire": Hazard("A wall of fire sweeps through the arena!", "agility", 14, ("running",), (25, 60), "Burned in the wildfire"),
    "flood": Hazard("A flash flood surges through the valleys!", "survival", 14, ("swimming",), (25, 55), "Drowned in the flood"),
    "mutts": Hazard("Howls echo. The Gamemakers have released mutts!", "strength", 15, ("fighting", "climbing"), (30, 70), "Torn apart by mutts"),
    "poison_fog": Hazard("A thick, poisonous fog rolls in.", "agility", 13, ("running",), (20, 50), "Choked by poison fog"),
    "sandstorm": Hazard("A blinding sandstorm tears across the dunes.", "survival", 14, ("navigation",), (15, 45), "Buried in the sandstorm"),
    "blizzard": Hazard("A blizzard hits and the temperature plummets.", "survival", 15, ("cold_resistance",), (20, 50), "Froze in the blizzard"),
    "killer_wasps": Hazard("A swarm of venomous wasps erupts from a hive.", "agility", 13, ("camouflage",), (20, 55), "Stung to death by wasps"),
    "earthquake": Hazard("The ground shakes violently and rocks fall.", "agility", 12, ("climbing",), (15, 45), "Crushed in the earthquake"),
    "tidal_wave": Hazard("A giant wave crashes over the island!", "survival", 15, ("swimming", "climbing"), (30, 65), "Swept away by the wave"),
    "collapsing_buildings": Hazard("Buildings start collapsing across the city.", "intelligence", 13, ("climbing",), (25, 60), "Crushed under rubble"),
}
