"""Built-in party content. Seeded once by key/text; your own additions and on/off switches are kept.

EVENT FORMAT (checked by app/schemas/content.py)
  key        unique slug
  phase      day | night | any
  terrains   [] = every arena, or e.g. ["forest", "jungle"]
  other      none | rival (not allied) | ally | any -> {other} in texts
  requires   has_item, feature, thirst_min, hunger_min, health_max, min_day, max_day,
             max_turn, min_alive, max_alive, finale
             (events with max_turn are openers: they always come first while they fit, like the Cornucopia)
  prompt     addressed to the player: {name} {other} {item} {arena}
  options    2-4 of:
               {key, label, check: {stat, dc | vs: "other", skills}, success: OUTCOME, failure: OUTCOME}
               {key, label, outcome: OUTCOME}            # no roll
  weight     relative chance (default 10); deadliness 0-3 (deadly events get likelier late in the game)

OUTCOME
  text          what happened
  me / other    {health -30..50, hunger, thirst, add_items, remove_items}  ("@weapon", "@supply" = random)
  drinks        [{who: me|other|all, sips 0-5, shots 0-2, reason}]
  fate          {who: me|other, kind: death|injury, damage, cause, killer: me|other, text, drink: {sips, shots}}
                -> the doomed player gets a fate card: accept, pay (a shot), challenge or dare
  ally          me and other become allies;  break_alliance: me leaves their alliance

The roll: d20 + stat + 3 per matching skill >= dc (stats 1-10). "vs" = both roll d20 + stat.
"""

def _death(cause, text, who="me", killer=None, sips=3, shots=0):
    return {"who": who, "kind": "death", "cause": cause, "killer": killer, "text": text,
            "drink": {"sips": sips, "shots": shots}}


def _injury(cause, text, damage=50, who="me", killer=None, sips=2):
    return {"who": who, "kind": "injury", "damage": damage, "cause": cause, "killer": killer, "text": text,
            "drink": {"sips": sips, "shots": 0}}


def _sip(n=1, reason="", who="me"):
    return [{"who": who, "sips": n, "reason": reason}]


WATER = ["river", "lake", "oasis", "frozen_lake", "beach"]

EVENTS: list[dict] = [
    # ---- the opening -----------------------------------------------------------
    {
        "key": "cornucopia", "title": "The Cornucopia", "phase": "day", "requires": {"max_turn": 1},
        "weight": 1000, "deadliness": 2,
        "prompt": "{name}, the gong sounds. The Cornucopia glitters with weapons and packs, and everyone is already running.",
        "options": [
            {"key": "sprint", "label": "Sprint for the weapons",
             "check": {"stat": "agility", "dc": 15, "skills": ["running"]},
             "success": {"text": "{name} gets there first and runs off armed.", "me": {"add_items": ["@weapon", "@supply"]}},
             "failure": {"text": "{name} reaches the pile a second too late.",
                         "fate": _injury("Cut down in the bloodbath", "A blade swings at {name} in the chaos.", 60)}},
            {"key": "grab_pack", "label": "Grab the nearest backpack and run",
             "check": {"stat": "survival", "dc": 11},
             "success": {"text": "{name} snatches a pack and disappears.", "me": {"add_items": ["@supply"]}},
             "failure": {"text": "{name} trips over the pack and gets kicked in the ribs.", "me": {"health": -15},
                         "drinks": _sip(1, "clumsy start")}},
            {"key": "flee", "label": "Run the other way",
             "outcome": {"text": "{name} sprints for the trees while the others fight.",
                         "drinks": _sip(1, "ran from the Cornucopia")}},
        ],
    },
    # ---- encounters with rivals ---------------------------------------------------
    {
        "key": "alliance_offer", "title": "An offer", "phase": "day", "other": "rival", "requires": {"min_alive": 4},
        "prompt": "{name}, {other} steps out with empty hands raised. \"Together we last longer.\"",
        "options": [
            {"key": "accept", "label": "Shake on it",
             "outcome": {"text": "{name} and {other} are now allies.", "ally": True,
                         "drinks": [{"who": "me", "sips": 1, "reason": "new alliance"}, {"who": "other", "sips": 1, "reason": "new alliance"}]}},
            {"key": "refuse", "label": "Refuse and back away", "outcome": {"text": "{name} walks away. {other} doesn't forget it."}},
            {"key": "backstab", "label": "Smile, shake hands, then strike",
             "check": {"stat": "strength", "vs": "other", "skills": ["fighting"]},
             "success": {"text": "{name}'s handshake turns into a blade.", "drinks": _sip(1, "betrayal witnessed", "all"),
                         "fate": _death("Betrayed by {name}", "{other} never saw it coming.", who="other", killer="me", shots=1, sips=0)},
             "failure": {"text": "{other} sees the move coming.",
                         "fate": _injury("Stabbed by {other}", "{other} turns the blade back on {name}.", 55, killer="other")}},
        ],
    },
    {
        "key": "canteen_ambush", "title": "Unaware", "phase": "day", "other": "rival",
        "prompt": "{name}, {other} is kneeling by the water with their back to you.",
        "options": [
            {"key": "attack", "label": "Attack",
             "check": {"stat": "strength", "vs": "other", "skills": ["fighting"]},
             "success": {"text": "{name} strikes before {other} can turn.",
                         "fate": _death("Killed by {name}", "{name} is on top of {other}.", who="other", killer="me")},
             "failure": {"text": "{other} hears a twig snap and turns, ready.",
                         "fate": _injury("Wounded by {other}", "{other} slashes back at {name}.", 50, killer="other")}},
            {"key": "steal", "label": "Sneak in and steal their pack",
             "check": {"stat": "stealth", "dc": 14, "skills": ["camouflage"]},
             "success": {"text": "{name} lifts the pack without a sound.", "me": {"add_items": ["@supply"]}},
             "failure": {"text": "{other} spots {name} and screams. Everyone heard that.", "me": {"health": -10},
                         "drinks": _sip(2, "caught stealing")}},
            {"key": "leave", "label": "Let them be", "outcome": {"text": "{name} melts back into the trees."}},
        ],
    },
    {
        "key": "truce_shout", "title": "Face to face", "other": "rival",
        "prompt": "{name}, you round a rock and come face to face with {other}. Nobody moves.",
        "options": [
            {"key": "talk", "label": "Talk your way out",
             "check": {"stat": "charisma", "dc": 14, "skills": ["persuasion"]},
             "success": {"text": "{name} talks {other} into a truce, and maybe more.", "ally": True},
             "failure": {"text": "{other} isn't buying it.",
                         "fate": _injury("Attacked by {other}", "{other} lunges at {name}.", 45, killer="other")}},
            {"key": "fight", "label": "Fight",
             "check": {"stat": "strength", "vs": "other", "skills": ["fighting"]},
             "success": {"text": "{name} wins the brawl.",
                         "fate": _injury("Beaten by {name}", "{name} has {other} pinned.", 60, who="other", killer="me")},
             "failure": {"text": "{other} wins the brawl.",
                         "fate": _injury("Beaten by {other}", "{other} has {name} pinned.", 60, killer="other")}},
            {"key": "run", "label": "Run", "check": {"stat": "agility", "dc": 12, "skills": ["running"]},
             "success": {"text": "{name} is gone before {other} reacts."},
             "failure": {"text": "{name} trips while running.", "me": {"health": -15}, "drinks": _sip(1, "tripped")}},
        ],
    },
    {
        "key": "supply_drop", "title": "Parachute", "phase": "day", "other": "rival",
        "prompt": "{name}, a silver parachute drifts down between you and {other}.",
        "options": [
            {"key": "race", "label": "Race for it",
             "check": {"stat": "agility", "vs": "other", "skills": ["running"]},
             "success": {"text": "{name} grabs the parachute first.", "me": {"add_items": ["@weapon"], "health": 10}},
             "failure": {"text": "{other} gets there first, and swings.",
                         "fate": _injury("Hit by {other} at the supply drop", "{other} turns on {name}.", 40, killer="other")}},
            {"key": "let_go", "label": "Let them have it",
             "outcome": {"text": "{other} takes the gift. {name} lives to sulk.", "other": {"add_items": ["@supply"]},
                         "drinks": _sip(1, "gave up a sponsor gift")}},
        ],
    },
    {
        "key": "wounded_rival", "title": "Limping", "other": "rival", "deadliness": 2, "requires": {"min_day": 2},
        "prompt": "{name}, you find {other} limping and bleeding behind a fallen log.",
        "options": [
            {"key": "finish", "label": "Finish it", "check": {"stat": "strength", "dc": 9},
             "success": {"text": "{name} doesn't hesitate.", "drinks": _sip(1, "ruthless", "all"),
                         "fate": _death("Finished off by {name}", "{name} stands over {other}.", who="other", killer="me")},
             "failure": {"text": "{other} still has some fight left.",
                         "fate": _injury("Stabbed by {other}", "{other} lashes out from the ground.", 40, killer="other")}},
            {"key": "help", "label": "Patch them up",
             "check": {"stat": "intelligence", "dc": 12, "skills": ["medicine"]},
             "success": {"text": "{name} binds the wound. {other} owes them now.", "ally": True, "other": {"health": 25}},
             "failure": {"text": "{other} panics and stabs at {name}.",
                         "fate": _injury("Stabbed by {other}", "{other} doesn't trust the hand.", 35, killer="other")}},
            {"key": "walk", "label": "Walk away", "outcome": {"text": "{name} leaves {other} to the arena."}},
        ],
    },
    # ---- allies -------------------------------------------------------------------
    {
        "key": "ally_food", "title": "Sharing", "other": "ally",
        "prompt": "{name}, your ally {other} hands you half of their last ration.",
        "options": [
            {"key": "eat", "label": "Eat it together",
             "outcome": {"text": "{name} and {other} eat in silence.", "me": {"hunger": -40}, "other": {"hunger": -20},
                         "drinks": [{"who": "me", "sips": 1, "reason": "toast to the alliance"}, {"who": "other", "sips": 1, "reason": "toast to the alliance"}]}},
            {"key": "refuse", "label": "Tell them to keep it",
             "outcome": {"text": "{name} refuses. {other} looks touched.", "other": {"hunger": -40}}},
        ],
    },
    {
        "key": "ally_watch", "title": "First watch", "phase": "night", "other": "ally",
        "prompt": "{name}, {other} is exhausted. Someone has to keep watch.",
        "options": [
            {"key": "watch", "label": "Take first watch", "check": {"stat": "survival", "dc": 11},
             "success": {"text": "{name} keeps watch all night. Both wake up rested.", "me": {"health": 10}, "other": {"health": 15}},
             "failure": {"text": "{name} falls asleep on watch. Something stole from their packs.", "me": {"remove_items": ["water_bottle"]},
                         "drinks": _sip(2, "fell asleep on watch")}},
            {"key": "sleep", "label": "Let {other} watch", "outcome": {"text": "{name} sleeps like a baby.", "me": {"health": 15}}},
        ],
    },
    {
        "key": "last_alliance", "title": "Only you two", "phase": "night", "other": "ally", "deadliness": 3,
        "requires": {"max_alive": 4},
        "prompt": "{name}, so few are left. {other} is asleep next to you. There can only be one victor.",
        "options": [
            {"key": "strike", "label": "Strike now",
             "check": {"stat": "stealth", "vs": "other", "skills": ["camouflage"]},
             "success": {"text": "{name} breaks the alliance in the worst way.", "break_alliance": True,
                         "drinks": _sip(1, "the ultimate betrayal", "all"),
                         "fate": _death("Betrayed in their sleep by {name}", "{other} wakes with {name}'s knife at their throat.",
                                        who="other", killer="me", shots=1, sips=0)},
             "failure": {"text": "{other} was only pretending to sleep.", "break_alliance": True,
                         "fate": _death("Killed by their own ally {other}", "{other} turns the knife on {name}.", killer="other", shots=1, sips=0)}},
            {"key": "loyal", "label": "Stay loyal, for now",
             "outcome": {"text": "{name} keeps watch over {other}. For now.", "drinks": _sip(1, "loyalty")}},
            {"key": "slip_away", "label": "Slip away in the dark",
             "outcome": {"text": "{name} disappears before dawn. The alliance is over.", "break_alliance": True}},
        ],
    },
    # ---- needs ----------------------------------------------------------------------
    {
        "key": "river_water", "title": "Water", "requires": {"thirst_min": 30, "feature": WATER},
        "prompt": "{name}, your throat is sandpaper. There's water nearby, but it looks murky.",
        "options": [
            {"key": "drink", "label": "Drink it straight", "check": {"stat": "survival", "dc": 12},
             "success": {"text": "The water is clean. {name} drinks deep.", "me": {"thirst": -100}},
             "failure": {"text": "The water was bad. {name} spends the afternoon regretting it.", "me": {"thirst": -60, "health": -25},
                         "drinks": _sip(1, "bad water")}},
            {"key": "boil", "label": "Boil it first (takes time)", "check": {"stat": "intelligence", "dc": 10},
             "success": {"text": "{name} boils the water. Safe and warm.", "me": {"thirst": -80}},
             "failure": {"text": "The smoke gives {name} away. They grab a few sips and run.", "me": {"thirst": -30, "health": -10}}},
        ],
    },
    {
        "key": "desperate_thirst", "title": "Dying of thirst", "requires": {"thirst_min": 60},
        "prompt": "{name}, your vision is blurring. You need water now.",
        "options": [
            {"key": "dew", "label": "Lick dew off the leaves", "check": {"stat": "survival", "dc": 12},
             "success": {"text": "It's slow, but it's enough.", "me": {"thirst": -40}},
             "failure": {"text": "There isn't enough dew.", "me": {"health": -20}}},
            {"key": "puddle", "label": "Drink from a muddy puddle",
             "outcome": {"text": "{name} drinks the puddle. It's disgusting.", "me": {"thirst": -60, "health": -15},
                         "drinks": _sip(1, "puddle water")}},
        ],
    },
    {
        "key": "berries", "title": "Dark berries", "deadliness": 2, "requires": {"hunger_min": 30},
        "prompt": "{name}, a bush heavy with dark, shiny berries. Your stomach growls.",
        "options": [
            {"key": "eat", "label": "Eat a handful", "check": {"stat": "intelligence", "dc": 14, "skills": ["botany", "foraging"]},
             "success": {"text": "{name} picks only the safe ones.", "me": {"hunger": -50}},
             "failure": {"text": "{name}'s lips go numb.",
                         "fate": _injury("Poisoned by berries", "The berries were poison. {name} is convulsing.", 55)}},
            {"key": "skip", "label": "Walk past", "outcome": {"text": "{name} walks past, still hungry.", "me": {"hunger": 10}}},
        ],
    },
    {
        "key": "hunt", "title": "A deer", "phase": "day", "requires": {"has_item": ["bow", "spear", "knife", "axe"]},
        "prompt": "{name}, a deer grazes thirty steps away. Your {item} feels heavy in your hand.",
        "options": [
            {"key": "hunt", "label": "Hunt it", "check": {"stat": "agility", "dc": 13, "skills": ["hunting", "archery", "spear"]},
             "success": {"text": "{name} brings it down. Tonight they feast.", "me": {"hunger": -80, "health": 10}},
             "failure": {"text": "The deer bolts. {name} curses loudly.", "drinks": _sip(1, "missed the deer")}},
            {"key": "leave", "label": "Too risky, let it go", "outcome": {"text": "{name} watches it go."}},
        ],
    },
    {
        "key": "snare", "title": "Snares", "phase": "day",
        "prompt": "{name}, rabbit tracks everywhere. You have some wire and a little time.",
        "options": [
            {"key": "set", "label": "Set snares", "check": {"stat": "survival", "dc": 13, "skills": ["trapping"]},
             "success": {"text": "{name} catches two rabbits.", "me": {"hunger": -50}},
             "failure": {"text": "{name} catches their own foot.", "me": {"health": -10}, "drinks": _sip(1, "trapped yourself")}},
            {"key": "forage", "label": "Forage for roots instead", "check": {"stat": "survival", "dc": 11, "skills": ["foraging"]},
             "success": {"text": "{name} digs up something edible.", "me": {"hunger": -30}},
             "failure": {"text": "{name} finds nothing but dirt."}},
        ],
    },
    {
        "key": "bugs", "title": "Desperate dinner", "requires": {"hunger_min": 60},
        "prompt": "{name}, you're starving. A log nearby is full of fat white grubs.",
        "options": [
            {"key": "eat", "label": "Eat the grubs",
             "outcome": {"text": "{name} eats the grubs. Crunchy.", "me": {"hunger": -40}, "drinks": _sip(1, "ate bugs")}},
            {"key": "refuse", "label": "Absolutely not", "outcome": {"text": "{name} stays hungry and proud.", "me": {"health": -10}}},
        ],
    },
    {
        "key": "first_aid", "title": "Bandages", "requires": {"health_max": 70},
        "prompt": "{name}, your wounds are getting worse. You find an abandoned camp with a torn medical kit.",
        "options": [
            {"key": "treat", "label": "Treat your wounds", "check": {"stat": "intelligence", "dc": 12, "skills": ["medicine"]},
             "success": {"text": "{name} cleans and stitches the wound.", "me": {"health": 40}},
             "failure": {"text": "{name} makes a mess of it, but it helps a bit.", "me": {"health": 10}}},
            {"key": "take", "label": "Pack it up for later", "outcome": {"text": "{name} pockets the kit.", "me": {"add_items": ["first_aid"]}}},
        ],
    },
    # ---- the Capitol --------------------------------------------------------------
    {
        "key": "sponsors", "title": "Cameras", "phase": "day", "weight": 6,
        "prompt": "{name}, you can feel the cameras on you. The sponsors are watching.",
        "options": [
            {"key": "charm", "label": "Wink at the camera", "check": {"stat": "charisma", "dc": 14, "skills": ["persuasion"]},
             "success": {"text": "A silver parachute floats down for {name}.", "me": {"add_items": ["@supply"], "health": 15}},
             "failure": {"text": "The Capitol laughs at {name}. Nothing comes.", "drinks": _sip(2, "cringe on camera")}},
            {"key": "dance", "label": "Do a little victory dance", "check": {"stat": "agility", "dc": 13},
             "success": {"text": "The crowd loves it. {name} gets a gift.", "me": {"add_items": ["food_pack"]}},
             "failure": {"text": "{name} falls on their face. On live TV.", "me": {"health": -5}, "drinks": _sip(2, "fell on live TV")}},
            {"key": "ignore", "label": "Ignore them", "outcome": {"text": "{name} keeps their dignity and nothing else."}},
        ],
    },
    {
        "key": "rebel", "title": "Defiance", "weight": 5, "deadliness": 1,
        "prompt": "{name}, the anger boils over. You could give the Capitol a show they won't like.",
        "options": [
            {"key": "defy", "label": "Raise a fist to the sky", "check": {"stat": "charisma", "dc": 13},
             "success": {"text": "Somewhere, people are cheering for {name}.", "drinks": _sip(1, "for the rebel", "all")},
             "failure": {"text": "The Gamemakers don't like that.",
                         "fate": _injury("Punished by the Gamemakers", "A bolt of fire drops out of the sky at {name}.", 35)}},
            {"key": "bow", "label": "Bow politely instead", "outcome": {"text": "{name} bows. The Capitol is pleased.", "drinks": _sip(1, "coward")}},
        ],
    },
    {
        "key": "riddle", "title": "The plaque", "phase": "day", "weight": 6,
        "prompt": "{name}, a metal plaque with a riddle. Beneath it, a locked crate.",
        "options": [
            {"key": "solve", "label": "Solve it", "check": {"stat": "intelligence", "dc": 15},
             "success": {"text": "Click. The crate opens for {name}.", "me": {"add_items": ["@weapon", "@supply"]}},
             "failure": {"text": "Wrong answer. A loud buzzer mocks {name} across the arena.", "drinks": _sip(2, "wrong answer")}},
            {"key": "smash", "label": "Smash it open", "check": {"stat": "strength", "dc": 16},
             "success": {"text": "{name} breaks the lock.", "me": {"add_items": ["@supply"]}},
             "failure": {"text": "{name} hurts their hand.", "me": {"health": -15}}},
        ],
    },
    # ---- the arena ----------------------------------------------------------------
    {
        "key": "mutts", "title": "Mutts", "deadliness": 3, "requires": {"min_day": 2},
        "prompt": "{name}, howling. Something big is coming through the trees, fast.",
        "options": [
            {"key": "run", "label": "Run", "check": {"stat": "agility", "dc": 15, "skills": ["running"]},
             "success": {"text": "{name} outruns the pack."},
             "failure": {"text": "The mutts are faster.", "fate": _death("Torn apart by mutts", "The pack surrounds {name}.")}},
            {"key": "climb", "label": "Climb", "check": {"stat": "agility", "dc": 13, "skills": ["climbing"]},
             "success": {"text": "{name} spends a long night in a tree, but alive."},
             "failure": {"text": "A branch snaps.", "fate": _injury("Mauled by mutts", "Jaws close on {name}'s leg.", 60)}},
            {"key": "fight", "label": "Stand and fight", "check": {"stat": "strength", "dc": 17, "skills": ["fighting"]},
             "success": {"text": "{name} kills the leader. The pack scatters.", "me": {"add_items": ["mutt fang"]},
                         "drinks": _sip(1, "for the mutt slayer", "all")},
             "failure": {"text": "Too many of them.", "fate": _death("Torn apart by mutts", "{name} goes down under the pack.")}},
        ],
    },
    {
        "key": "landmines", "title": "Strange ground", "phase": "day", "deadliness": 3, "weight": 6,
        "prompt": "{name}, the ground ahead is too smooth. Freshly dug.",
        "options": [
            {"key": "cross", "label": "Cross carefully", "check": {"stat": "agility", "dc": 14},
             "success": {"text": "Step by step, {name} makes it across."},
             "failure": {"text": "Click.", "fate": _death("Stepped on a mine", "{name} feels the plate sink under their foot.")}},
            {"key": "around", "label": "Go the long way", "check": {"stat": "survival", "dc": 10, "skills": ["navigation"]},
             "success": {"text": "{name} finds a safe path around."},
             "failure": {"text": "{name} walks in circles all day.", "me": {"hunger": 20, "thirst": 20}}},
        ],
    },
    {
        "key": "fire_wall", "title": "Fire", "phase": "day", "deadliness": 2, "requires": {"min_day": 2},
        "terrains": ["forest", "jungle"],
        "prompt": "{name}, the Gamemakers are bored. A wall of fire is racing toward you.",
        "options": [
            {"key": "uphill", "label": "Run uphill", "check": {"stat": "agility", "dc": 14, "skills": ["running"]},
             "success": {"text": "{name} escapes the flames, coughing."},
             "failure": {"text": "The fire is faster.", "fate": _injury("Burned in the fire", "The flames catch {name}.", 55)}},
            {"key": "dig", "label": "Dig in and cover yourself", "check": {"stat": "survival", "dc": 15},
             "success": {"text": "{name} survives under a blanket of wet earth."},
             "failure": {"text": "Not deep enough.", "fate": _death("Burned alive", "The fire rolls over {name}.")}},
        ],
    },
    {
        "key": "wasps", "title": "The hive", "terrains": ["forest", "jungle"],
        "prompt": "{name}, a huge wasp nest hangs above your path. It's buzzing angrily.",
        "options": [
            {"key": "smoke", "label": "Smoke it out for the honey", "check": {"stat": "intelligence", "dc": 13},
             "success": {"text": "{name} gets the honey without a sting.", "me": {"hunger": -40}},
             "failure": {"text": "The swarm wakes up.", "fate": _injury("Stung by wasps", "Hundreds of wasps cover {name}.", 45)}},
            {"key": "avoid", "label": "Sneak past", "check": {"stat": "stealth", "dc": 11, "skills": ["camouflage"]},
             "success": {"text": "{name} tiptoes past."},
             "failure": {"text": "A few stings, nothing worse.", "me": {"health": -10}, "drinks": _sip(1, "stung")}},
        ],
    },
    {
        "key": "snake", "title": "Snake", "terrains": ["jungle", "forest", "island"],
        "prompt": "{name}, a bright green snake is coiled on the branch next to your face.",
        "options": [
            {"key": "freeze", "label": "Freeze", "check": {"stat": "stealth", "dc": 12},
             "success": {"text": "The snake loses interest."},
             "failure": {"text": "It strikes.", "fate": _injury("Bitten by a snake", "Fangs sink into {name}'s arm.", 50)}},
            {"key": "grab", "label": "Grab it (dinner!)", "check": {"stat": "agility", "dc": 16, "skills": ["hunting"]},
             "success": {"text": "{name} has dinner.", "me": {"hunger": -40}, "drinks": _sip(1, "for the snake catcher", "all")},
             "failure": {"text": "Bad idea.", "fate": _injury("Bitten by a snake", "The snake bites {name} twice.", 65)}},
        ],
    },
    {
        "key": "sandstorm", "title": "Sandstorm", "terrains": ["desert"], "deadliness": 2,
        "prompt": "{name}, the horizon turns brown. A sandstorm is coming.",
        "options": [
            {"key": "dig", "label": "Dig in behind a dune", "check": {"stat": "survival", "dc": 14, "skills": ["navigation"]},
             "success": {"text": "{name} waits it out."},
             "failure": {"text": "The dune collapses.", "fate": _injury("Buried in the sandstorm", "Sand pours over {name}.", 45)}},
            {"key": "push", "label": "Push through to the ruins", "check": {"stat": "agility", "dc": 15},
             "success": {"text": "{name} finds shelter in the ruins.", "me": {"add_items": ["@supply"]}},
             "failure": {"text": "{name} gets lost in the storm.", "me": {"health": -20, "thirst": 30}}},
        ],
    },
    {
        "key": "thin_ice", "title": "Thin ice", "terrains": ["tundra"], "deadliness": 2,
        "prompt": "{name}, the frozen lake is the fastest way across. The ice creaks.",
        "options": [
            {"key": "cross", "label": "Cross the ice", "check": {"stat": "agility", "dc": 14, "skills": ["cold_resistance"]},
             "success": {"text": "{name} makes it across."},
             "failure": {"text": "Crack.", "fate": _death("Fell through the ice", "The ice gives way under {name}.")}},
            {"key": "around", "label": "Walk around", "outcome": {"text": "{name} takes the long way.", "me": {"hunger": 15, "thirst": 10}}},
        ],
    },
    {
        "key": "blizzard_night", "title": "Blizzard", "phase": "night", "terrains": ["tundra"],
        "prompt": "{name}, the temperature is falling fast. A blizzard is coming.",
        "options": [
            {"key": "cave", "label": "Find a cave", "check": {"stat": "survival", "dc": 13, "skills": ["cold_resistance", "navigation"]},
             "success": {"text": "{name} finds a dry cave.", "me": {"health": 10}},
             "failure": {"text": "No shelter. {name} shivers all night.",
                         "fate": _injury("Frostbite", "{name} can't feel their fingers.", 40)}},
            {"key": "walk", "label": "Keep walking to stay warm", "outcome": {"text": "{name} walks all night.", "me": {"health": -15, "hunger": 20}}},
        ],
    },
    {
        "key": "flooded_tunnel", "title": "Flooded tunnel", "terrains": ["urban"],
        "prompt": "{name}, a flooded subway tunnel. Something shiny glints under the water.",
        "options": [
            {"key": "dive", "label": "Dive for it", "check": {"stat": "survival", "dc": 14, "skills": ["swimming"]},
             "success": {"text": "{name} comes up with a prize.", "me": {"add_items": ["@weapon"]}},
             "failure": {"text": "{name} gets stuck under a beam.",
                         "fate": _injury("Nearly drowned", "{name} is running out of air.", 50)}},
            {"key": "leave", "label": "Not worth it", "outcome": {"text": "{name} moves on."}},
        ],
    },
    {
        "key": "collapsing_floor", "title": "Rotten floor", "terrains": ["urban"], "deadliness": 2,
        "prompt": "{name}, you hear something upstairs in the ruined building. The floor groans under you.",
        "options": [
            {"key": "climb", "label": "Climb up to look", "check": {"stat": "agility", "dc": 13, "skills": ["climbing"]},
             "success": {"text": "Upstairs: an abandoned camp.", "me": {"add_items": ["@supply"]}},
             "failure": {"text": "The floor gives way.", "fate": _injury("Fell through a floor", "{name} crashes down a storey.", 50)}},
            {"key": "leave", "label": "Back out slowly", "outcome": {"text": "{name} backs out. Smart."}},
        ],
    },
    {
        "key": "tide", "title": "The tide", "terrains": ["island"], "deadliness": 2,
        "prompt": "{name}, the sandbar to the next island is disappearing. The tide is coming in fast.",
        "options": [
            {"key": "race", "label": "Race the tide", "check": {"stat": "agility", "dc": 13, "skills": ["running", "swimming"]},
             "success": {"text": "{name} makes it across, soaked."},
             "failure": {"text": "The water is up to {name}'s chest.",
                         "fate": _injury("Swept away by the tide", "The current pulls {name} under.", 50)}},
            {"key": "wait", "label": "Wait for low tide", "outcome": {"text": "{name} waits all day.", "me": {"hunger": 15, "thirst": 15}}},
        ],
    },
    # ---- night ----------------------------------------------------------------------
    {
        "key": "tree_sleep", "title": "A place to sleep", "phase": "night",
        "prompt": "{name}, it's getting dark. Where do you sleep?",
        "options": [
            {"key": "tree", "label": "High up in a tree", "check": {"stat": "agility", "dc": 12, "skills": ["climbing"]},
             "success": {"text": "{name} sleeps safely in the branches.", "me": {"health": 15}},
             "failure": {"text": "{name} falls out of the tree at midnight.", "me": {"health": -20}, "drinks": _sip(1, "fell out of a tree")}},
            {"key": "bushes", "label": "Hidden in the bushes", "check": {"stat": "stealth", "dc": 11, "skills": ["camouflage"]},
             "success": {"text": "Nobody finds {name}.", "me": {"health": 10}},
             "failure": {"text": "Something sniffs around {name} all night.", "me": {"health": -5}}},
        ],
    },
    {
        "key": "campfire", "title": "Cold night", "phase": "night", "deadliness": 1,
        "prompt": "{name}, it's freezing. A fire would help, but the light carries far.",
        "options": [
            {"key": "fire", "label": "Light a fire", "check": {"stat": "stealth", "dc": 13},
             "success": {"text": "{name} keeps warm. Nobody notices.", "me": {"health": 15}},
             "failure": {"text": "Footsteps in the dark. Someone saw the fire.",
                         "fate": _injury("Ambushed at their campfire", "Shapes come out of the dark toward {name}.", 50)}},
            {"key": "cold", "label": "Stay cold and hidden", "outcome": {"text": "{name} shivers until dawn.", "me": {"health": -5}}},
        ],
    },
    {
        "key": "cave_share", "title": "The cave", "phase": "night", "other": "any",
        "prompt": "{name}, you find a dry cave. Someone is already inside: {other}.",
        "options": [
            {"key": "share", "label": "Ask to share it", "check": {"stat": "charisma", "dc": 12, "skills": ["persuasion"]},
             "success": {"text": "{name} and {other} share the cave and a few stories.", "ally": True, "me": {"health": 10}},
             "failure": {"text": "{other} attacks the intruder.",
                         "fate": _injury("Attacked by {other} in a cave", "{other} comes at {name} with a rock.", 40, killer="other")}},
            {"key": "steal", "label": "Wait until they sleep, then rob them",
             "check": {"stat": "stealth", "vs": "other", "skills": ["camouflage"]},
             "success": {"text": "{name} leaves with {other}'s best stuff.", "me": {"add_items": ["@supply"]},
                         "drinks": _sip(1, "robbed in your sleep", "other")},
             "failure": {"text": "{other} wakes up mid-theft.",
                         "fate": _injury("Caught stealing by {other}", "{other} grabs {name}'s wrist.", 45, killer="other")}},
            {"key": "leave", "label": "Find somewhere else", "outcome": {"text": "{name} sleeps outside.", "me": {"health": -5}}},
        ],
    },
    {
        "key": "voices", "title": "Voices", "phase": "night", "deadliness": 2,
        "prompt": "{name}, someone is calling your name from the dark. It sounds like home.",
        "options": [
            {"key": "follow", "label": "Follow the voice", "check": {"stat": "intelligence", "dc": 14},
             "success": {"text": "{name} realizes it's a trap and finds the speaker box. And a supply crate behind it.",
                         "me": {"add_items": ["@supply"]}},
             "failure": {"text": "It was a trap.", "fate": _injury("Caught in a Gamemaker trap", "The ground opens under {name}.", 50)}},
            {"key": "ears", "label": "Cover your ears and hum", "outcome": {"text": "{name} hums until dawn.", "drinks": _sip(1, "creepy night")}},
        ],
    },
    {
        "key": "nightmare", "title": "Nightmares", "phase": "night", "deadliness": 0,
        "prompt": "{name}, you wake up screaming from a nightmare. Did anyone hear?",
        "options": [
            {"key": "quiet", "label": "Clamp your hand over your mouth", "check": {"stat": "stealth", "dc": 12},
             "success": {"text": "Silence. {name} goes back to sleep.", "me": {"health": 10}},
             "failure": {"text": "Everyone heard it.", "drinks": _sip(2, "screamed in your sleep")}},
            {"key": "sing", "label": "Sing to calm yourself", "outcome": {"text": "{name} sings a lullaby. Badly.", "drinks": _sip(1, "the lullaby")}},
        ],
    },
    {
        "key": "rain", "title": "Rain", "phase": "night", "deadliness": 0,
        "prompt": "{name}, it starts to rain.",
        "options": [
            {"key": "collect", "label": "Collect rainwater", "check": {"stat": "survival", "dc": 9},
             "success": {"text": "{name} fills every container they have.", "me": {"thirst": -70}},
             "failure": {"text": "{name} only gets wet.", "me": {"thirst": -20, "health": -5}}},
            {"key": "sleep", "label": "Sleep through it", "outcome": {"text": "{name} sleeps, soaked.", "me": {"health": 10}}},
        ],
    },
    # ---- quiet moments --------------------------------------------------------------
    {
        "key": "quiet_day", "title": "Quiet", "deadliness": 0, "weight": 12,
        "prompt": "{name}, for once nothing is trying to kill you.",
        "options": [
            {"key": "rest", "label": "Rest", "outcome": {"text": "{name} rests.", "me": {"health": 15}}},
            {"key": "scout", "label": "Scout the arena", "check": {"stat": "survival", "dc": 12, "skills": ["tracking", "navigation"]},
             "success": {"text": "{name} finds an abandoned pack.", "me": {"add_items": ["@supply"]}},
             "failure": {"text": "{name} gets lost and hungry.", "me": {"hunger": 15}}},
            {"key": "practice", "label": "Practise with a stick", "outcome": {"text": "{name} practises until their arms ache.",
                                                                              "drinks": _sip(1, "sweaty training")}},
        ],
    },
    {
        "key": "tracks", "title": "Footprints", "phase": "day",
        "prompt": "{name}, fresh footprints in the mud, heading toward the hills.",
        "options": [
            {"key": "follow", "label": "Follow them", "check": {"stat": "survival", "dc": 13, "skills": ["tracking"]},
             "success": {"text": "The tracks lead to an empty camp with supplies.", "me": {"add_items": ["@supply"]}},
             "failure": {"text": "The tracks lead {name} into thorns.", "me": {"health": -10}}},
            {"key": "cover", "label": "Cover your own tracks and hide", "outcome": {"text": "{name} hides their trail."}},
        ],
    },
    {
        "key": "knife_find", "title": "A glint", "phase": "day",
        "prompt": "{name}, something glints under a dead tribute's pack.",
        "options": [
            {"key": "take", "label": "Take it", "check": {"stat": "stealth", "dc": 10},
             "success": {"text": "{name} picks up a weapon.", "me": {"add_items": ["@weapon"]}},
             "failure": {"text": "It's booby-trapped.", "me": {"health": -20}, "drinks": _sip(1, "booby trap")}},
            {"key": "respect", "label": "Leave the dead in peace",
             "outcome": {"text": "{name} leaves a flower instead.", "drinks": _sip(1, "for the fallen", "all")}},
        ],
    },
    # ---- the finale -----------------------------------------------------------------
    {
        "key": "finale_cornered", "title": "The arena closes in", "other": "any", "deadliness": 3, "weight": 25,
        "requires": {"finale": True},
        "prompt": "{name}, the arena is shrinking. Walls of fire push you and {other} into the same clearing.",
        "options": [
            {"key": "fight", "label": "Fight", "check": {"stat": "strength", "vs": "other", "skills": ["fighting"]},
             "success": {"text": "{name} wins the final duel.", "drinks": _sip(1, "the final duel", "all"),
                         "fate": _death("Killed by {name} in the finale", "{name} is over {other}.", who="other", killer="me")},
             "failure": {"text": "{other} is stronger.",
                         "fate": _death("Killed by {other} in the finale", "{other} is over {name}.", killer="other")}},
            {"key": "outsmart", "label": "Outsmart them", "check": {"stat": "intelligence", "vs": "other"},
             "success": {"text": "{name} lures {other} into the fire.",
                         "fate": _death("Lured into the fire by {name}", "{other} stumbles toward the flames.", who="other", killer="me")},
             "failure": {"text": "{other} sees through it.",
                         "fate": _injury("Wounded by {other}", "{other} turns the trick around.", 60, killer="other")}},
            {"key": "hide", "label": "Hide and wait", "check": {"stat": "stealth", "dc": 16, "skills": ["camouflage"]},
             "success": {"text": "{name} disappears into the smoke."},
             "failure": {"text": "The fire finds {name}.", "fate": _injury("Burned in the finale", "Flames lick at {name}.", 70)}},
        ],
    },
]

TASKS: list[dict] = [
    # challenges: the room judges won or lost
    {"kind": "challenge", "text": "Arm wrestle.", "needs_opponent": True},
    {"kind": "challenge", "text": "Staring contest. First to blink or laugh loses.", "needs_opponent": True},
    {"kind": "challenge", "text": "Rock-paper-scissors, best of three.", "needs_opponent": True},
    {"kind": "challenge", "text": "Thumb war.", "needs_opponent": True},
    {"kind": "challenge", "text": "Rap battle: four lines each, the room picks the winner.", "needs_opponent": True},
    {"kind": "challenge", "text": "Name more countries in 30 seconds.", "needs_opponent": True},
    {"kind": "challenge", "text": "Balance a spoon on your nose longer.", "needs_opponent": True},
    {"kind": "challenge", "text": "Who can hold a plank longer.", "needs_opponent": True},
    {"kind": "challenge", "text": "Say \"the Gamemakers' grim game grows grimmer\" three times fast without a mistake."},
    {"kind": "challenge", "text": "Name 10 animals in 15 seconds."},
    {"kind": "challenge", "text": "Stand on one leg with your eyes closed for 20 seconds."},
    {"kind": "challenge", "text": "Make the person on your left laugh within 30 seconds."},
    {"kind": "challenge", "text": "Recite the alphabet backwards in under 30 seconds."},
    {"kind": "challenge", "text": "Guess everyone's drink count so far, within 3 total."},
    {"kind": "challenge", "text": "Name every tribute still alive, and their arena items, from memory."},
    {"kind": "challenge", "text": "Draw a recognizable bird in 20 seconds. The room judges."},
    # dares: did they do it?
    {"kind": "dare", "text": "Give a dramatic 20-second speech about why you deserve to live."},
    {"kind": "dare", "text": "Do your best impression of another player. The room guesses who."},
    {"kind": "dare", "text": "Speak only in rhymes until your next turn."},
    {"kind": "dare", "text": "Let the person on your right pick the next song, and you have to dance to it."},
    {"kind": "dare", "text": "Sing the chorus of any song the room picks."},
    {"kind": "dare", "text": "Do 10 push-ups (or 20 squats)."},
    {"kind": "dare", "text": "Narrate your own death scene like a sports commentator."},
    {"kind": "dare", "text": "Talk like a Capitol TV host until your next turn."},
    {"kind": "dare", "text": "Give a sincere compliment to every player."},
    {"kind": "dare", "text": "Do a 15-second interpretive dance of how your tribute got here."},
    {"kind": "dare", "text": "Let the group give you a new nickname for the rest of the game."},
    {"kind": "dare", "text": "Tell an embarrassing (but harmless) story about yourself."},
    {"kind": "dare", "text": "Swap seats with the player who has drunk the most."},
    # toasts: everyone drinks (between phases)
    {"kind": "toast", "text": "A toast to the fallen.", "sips": 1},
    {"kind": "toast", "text": "The Capitol demands a toast to the Games.", "sips": 1},
    {"kind": "toast", "text": "Toast to whoever is winning. Hate them quietly.", "sips": 1},
    {"kind": "toast", "text": "The anthem plays. Everyone drinks.", "sips": 1},
    {"kind": "toast", "text": "To the sponsors, who are watching.", "sips": 1},
    {"kind": "toast", "text": "Dawn of a new day. Drink to surviving the night.", "sips": 1},
]
