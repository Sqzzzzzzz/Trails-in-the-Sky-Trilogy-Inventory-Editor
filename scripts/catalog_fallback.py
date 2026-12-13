"""Generate compact offline English cards from verified item identities and effects.

Only used during catalog maintenance. The application reads full descriptions
from local game archives. Never copy a narrative description as a fallback.
"""

from __future__ import annotations

import hashlib
import re

# These are short editor notes. Match on the verified English title only where
# the meaning is the same across all entries. Resolve collisions below.
_NOTES = {
    "Practice Weapon": "Training equipment",
    "Emergency Puppet": "Single-use revival with full recovery",
    "Topaz Talisman": "Earth affinity for attack and defense",
    "Sapphire Talisman": "Water affinity for attack and defense",
    "Ruby Talisman": "Fire affinity for attack and defense",
    "Emerald Talisman": "Wind affinity for attack and defense",
    "Night Goggles": "Night vision",
    "Zero Field Generator": "Counters orbal shutdown",
    "Bamboo Fishing Rod": "Basic fishing tackle, limited bait options",
    "Progress Rod": "All-purpose fishing tackle",
    "Piscis Heart": "Light tackle for smaller catches",
    "Lakelord II": "Heavy tackle for selected fishing spots",
    "Marine Star": "Saltwater tackle",
    "Metal Rod Trident": "Specialized tackle for giant catches",
    "Aqua Master": "Rare fishing tackle",
    "Bracer Notebook": "Bracer investigation log",
    "Junior Bracer Book": "Junior bracer records",
    "Gralsritter Notebook": "Gralsritter records",
    "Recipe Book": "Cooking reference",
    "Fishing Book": "Fishing records",
    "Monster Guide": "Enemy records",
    "Lighthouse Manual": "Reference for reading on site",
    "Recipe Copy": "Old Miss Bloom's Rolent recipe",
    "Liberl Kingdom Map": "Regional navigation",
    "Grancel Sewer Map": "Grancel underground routes",
    "Leiston Fortress Map": "Fortress plans",
    "Hundred Days War": "Military history of Liberl",
    "Kitty-Talk for Dummies": "Zeiss archives · cat language",
    "Tomorrow's Cooking": "Zeiss archives · culinary trends",
    "Septium Optic Annals": "Zeiss archives · research periodical",
    "The Erbe Woodpecker": "Archive book found at Elmo's pond",
    "31 Cypress Trees": "Archive book found at Sanktheim Gate",
    "Luke's Journal": "A bracer's personal diary",
    "Mayor's Referral": "Mayor Klaus → Malga Mine chief",
    "Elevator Key": "Activates the Malga Mine lift",
    "Septium Crystal": "Gift from the mine chief",
    "Quartz Fragment": "Damaged quartz",
    "Maintenance Kit": "Lighthouse repair supplies",
    "Orbment Light": "Replacement for a road lamp",
    "Father Divine's Letter": "For Father Holstein in Bose",
    "Servais Leaf": "From the mayor's attic",
    "The Mayor's Letter": "For General Morgan at Haken Gate",
    "Abandoned Mine Key": "Mine access from Ravennue's elder",
    "Gate Pass": "Entry to Bose",
    "Progressive Rod": "Standard fishing tackle",
    "Warehouse Key": "Found in southern Ruan",
    "Torn Map": "Nautical chart fragment",
    "Letter to Cassius": "Guild correspondence for Cassius Bright",
    "Bouquet": "Gift of flowers",
    "Black Notebook": "Number sequences from the bandit hideout",
    "Special Boxed Lunch": "Sandwich, paella and tea",
    "Drive Orbment": "Haulage vehicle component",
    "Back Room Key": "From the factory chief's office in Zeiss",
    "Dorothy's Photograph": "View of Leiston Fortress",
    "Black Orbment": "From a parcel for Cassius",
    "Junior Bracer Emblem": "Proof of junior rank",
    "Bracer Emblem": "Bracer Guild identification",
    "Letter to Faye": "Personal note from Private Brahm",
    "Attn. Factory Chief": "Guild referral for the factory director",
    "Detector Jammer": "Disrupts detection sensors",
    "Orbal Calculator": "Stolen Capel device",
    "Zemuria Moss": "Remedy ingredient from Kaldia",
    "Arve Sovereign Serum": "Moss-based remedy against toxins",
    "Gasoline Tank": "Fuel from the Republic",
    "Combustion Engine": "Fuel-powered machine",
    "Pump Shed Key": "Elmo pump shed access",
    "Grand Arena Ticket": "Spectator admission to the tournament",
    "Julia's Letter": "For Hilda at Grancel Castle",
    "Grancel Sewer Key A": "West sewer entrance",
    "Grancel Sewer Key B": "East sewer entrance",
    "Spare Key": "Erbe Royal Villa · main hall",
    "Invitation": "Royal banquet admission",
    "Registry Card": "Tournament registration",
    "Small Box": "Bracer training objective",
    "Room 202 Key": "Hotel Roenbaum room access",
    "Orbal Camera": "Museum photography equipment",
    "Orbment Parts": "Precision metal components",
    "Photograph of Raini": "Missing person investigation",
    "Metal Detector": "Locates orbment parts",
    "Back Gate Key": "Academy rear entrance",
    "Wooden Gate Key": "Elmo rear entrance",
    "Bobcat Ignition Key": "Starts the Bobcat",
    "Dark Chocolate": "Bittersweet gift",
    "Storage Room Key": "Bright residence storage access",
    "Harmonica": "Instrument from the Bright residence",
    "Murdock's Letter": "For Ruan's harbor master",
    "Hostage List": "Academy hostages recorded by Jill and Hans",
    "Original Gospel": "Original device from the floating city",
    "Joshua's Harmonica": "Instrument from Joshua",
    "Master Fisher Card": "Rank certificate for the Fisherman's Guild",
    "ID Unit": "Device from Grimsel Fortress",
    "Zemurian Ore": "Extremely hard ore",
    "Data Crystal Z": "Reacts to Zemurian Ore",
    "Overnight Ticket": "Party lodging at the Kingfisher Inn",
    "Photo of Joshua": "Dorothy's photo from the bandit hideout",
    "ID Card": "Level 1 shutter access",
    "ID Card 2": "Level 2 shutter access",
    "Bobcat's Key": "Found in a Grancel storehouse",
    "Treasury Key": "Grancel Castle treasury access",
    "Barracks Key": "Barracks access from Cid",
    "B-01 Key": "Barracks · floor 2",
    "Command Center Key": "Command center access from Kanone",
    "C-01 Key": "Command center · floor 1",
    "C-02 Key": "Command center · floor 2",
    "C-03 Key": "Command center · floor 3",
    "Chapel Key": "Chapel access from Ries",
    "Tournament Invitation": "Admission to higher tournament rounds",
    "Entrance Exam Results": "Kloe's admission to Jenis Royal Academy",
    "Sealing Stone": "Pulsing jewel",
}

_NEWS = {
    "Queen's": "Queen's birthday",
    "Vanished": "Lost airliner",
    "Disappearance": "Linde search",
    "Sky Bandits": "Linde case resolution",
    "Richard": "Interview with Richard",
    "Arson": "Ruan arson case",
    "Zeiss": "Zeiss factory incident",
    "Sedition": "Sedition rumors",
    "Victors": "Tournament results",
    "Coup": "Failed coup",
    "Rebuilding": "Army reforms",
    "Mayoral Election": "Ruan mayoral vote",
    "Clash": "Ruan candidates",
    "Earthquakes": "Earthquakes",
    "New Mayor": "Ruan election results",
    "Intelligence": "Intelligence Division",
    "Pact": "Diplomatic agreement",
    "Appears": "Dragon sighting",
    "Capture": "Dragon operation",
    "Reborn": "Royal Army",
    "Fire": "Kingdom attacked",
    "Siege": "Crimson invasion",
    "Flying City": "Fall of the flying city",
}

_QUARTZ = {
    "Information": "Inspect enemy status",
    "Cast 1": "Shorter casting time",
    "Cast 2": "Much shorter casting time",
    "Scent": "Attract nearby enemies",
    "Eagle Eye": "Spot distant enemies",
    "Haze": "Avoid enemy detection",
    "Cloak": "Disable encounters",
    "Heal": "Restore HP on foot",
    "Falcon Eye": "Minimap · enemies",
    "Detection": "Minimap · treasure",
    "Memory": "Minimap · doors",
    "Heaven's Eye": "Eagle Eye + Information",
    "Yin-Yang": "Haze + Heal",
    "Ingenuity": "Restore EP on foot",
    "Ingenuity 2": "Restore EP on foot and in combat",
    "Physical": "Physical damage ↓ · magic damage ↑",
    "Spiritual": "Magic damage ↓ · physical damage ↑",
    "Soul": "EP → CP in combat",
    "Nothingness": "Guaranteed random ailment",
    "Swiftness": "Start battles with an advantage",
    "Covert": "Haze + Information",
    "Divine Eye": "Scent + Eagle Eye + Information + Septium Vein + Luck",
}


def _quartz(name: str, text: str) -> str:
    affinity = ""
    if text.startswith("[Elemental:"):
        header, text = text.split("]\n")
        affinity = "\n" + header.split("Elemental Value: ")[1].replace("None", "No elemental value")
    if name in _QUARTZ:
        effect = _QUARTZ[name]
    elif text.startswith("Monster Only:"):
        return f"Monster Only: {name}"
    elif "Debug use" in text:
        effect = "Debug effect · " + name.removeprefix("Guaranteed ")
    elif name.startswith("Range "):
        effect = "Arts range " + text[text.index("+") :]
    elif name.startswith("Septium Vein"):
        values = re.findall(r"\d+", text)
        effect = "All sepith drops +" + "–".join(values)
    elif (
        "success" in text
        or "kills enemy" in text
        or name in {"Absorb", "Luck", "Gold Gem"}
        or name.startswith("EP Cut")
    ):
        rate = re.search(r"\d+%", text)[0]
        if name.startswith("Impede") or name == "Wood Gem":
            target = "arts and crafts" if "crafts" in text else "arts"
            effect = f"Interrupt {target} · {rate}"
        elif name.startswith("EP Cut") or name == "Gold Gem":
            effect = f"Arts cost −{rate}"
        elif name == "Luck":
            effect = f"Item drop rate +{rate}"
        elif name == "Absorb":
            effect = f"Recover {rate} of max HP per kill"
        elif name in {"Reflect", "Mirror"}:
            kind = "magic" if name == "Reflect" else "physical"
            effect = f"Reflect {kind} · {rate} · {text.split('. ')[-1]}"
        elif name == "Deathblow 2":
            effect = f"Instant KO · {rate} · breaks on use"
        else:
            title = name.split()[0]
            impact = {"Strike": "Critical hit", "Deathblow": "Instant KO", "Death": "Instant KO"}.get(
                title, title
            )
            effect = f"{impact} chance · {rate}"
        if " (" in text:
            effect += " (" + text.split(" (")[1]
    elif re.fullmatch(r"[A-Za-z0-9 ,+%/()\-]+", text) and re.search(r"[A-Z]{2,3}[+-]\d+", text):
        effect = text.replace("/", " / ")
    else:
        raise ValueError(f"Unreviewed quartz effect: {name}")
    return "Quartz · " + effect + affinity


def _book(name: str, text: str) -> str:
    if name.startswith("Liberl News"):
        head = text.split("]")[0]
        return "Newspaper · " + next(note for key, note in _NEWS.items() if key in head)
    if name.startswith(("Carnelia - ", "Gambler Jack - ")):
        return "Serialized fiction from Liberl"
    if name.startswith("The Doll Knight"):
        return "Republican Embassy reading copy"
    if name.startswith("Ruan Economics"):
        return "Royal Academy · economics trilogy"
    if name.startswith("Hertz's Adventure"):
        if "Tratt" in text:
            return "Archive book found on Tratt Plains Road"
        return "Zeiss archives · reading copy"
    if name == "Map of Le Locle":
        if "incomplete" in text:
            return "Partial map · " + ("includes forest" if "forest" in text else "lodge and channel")
        return "Training grounds overview"
    raise ValueError(f"Unreviewed book: {name}")


def _key(name: str, text: str) -> str:
    if name == "Guild Referral":
        return "For the farm owner at Perzel" if "Perzel" in text else "For a Liberl News journalist"
    if name == "Recommendation":
        return re.search(r"(\w+) Bracer Guild", text)[1] + " · bracer promotion"
    if name == "Boarding Pass":
        return "Airline reservation to " + ("Ruan" if "Ruan" in text else "Grancel")
    if name == "Rusted Key":
        return "Old Schoolhouse key" if "Schoolhouse" in text else "Key paired with a card"
    if name == "Security Card":
        return "Hangar lift access" if "hangar" in text else "From the Glorious"
    if name.endswith(" Cardkey"):
        return "Lakeside Laboratory access card"
    if name.startswith("Data Crystal "):
        return "Damaged data · " + re.search(r"(\w+) Tower", text)[0]
    if name == "Cube":
        if "garden" in text:
            return "Warp to the garden"
        return "Valleria Lake artifact · " + ("glowing" if "glow" in text else "inactive")
    raise ValueError(f"Unreviewed key item: {name}")


def _material(kind: int, text: str) -> str:
    if kind == 20:
        return "Ingredient for cooking"
    if kind == 23:
        water = "saltwater" if "sea fishing" in text else "freshwater"
        return f"Fishing bait · {water}"
    if kind == 24:
        value = re.search(r"Value: (\d+)", text)
        notes = ["Fishing catch"]
        if text.startswith("[Bait"):
            notes.append("usable as bait")
        if value:
            notes.append(f"value {value[1]}")
        return " · ".join(notes)
    raise ValueError(f"Unreviewed material type: {kind}")


def _summary(row: dict) -> str:
    name, cat, text = row["name"], row["category"], row["description"]
    if not text:
        return ""
    if cat == "quartz":
        return _quartz(name, text)
    if cat == "material":
        return _material(row["icon"], text)
    if cat == "book":
        return _NOTES.get(name) or _book(name, text)
    if cat == "key":
        return _NOTES.get(name) or _key(name, text)
    if text.startswith("[") and cat in ("accessory", "weapon", "armor", "food", "consumable"):
        # A few English effect headers have no closing bracket. Always stop
        # at the first line so unrelated narrative text never gets exported.
        effect = text.splitlines()[0][1:].partition("]")[0].strip()
        effect = re.sub(r"(Heals|Restores) (\d+)(HP|CP|EP)", r"Restore \2 \3", effect)
        effect = re.sub(r"\b(HP|CP)(\d+)", r"Restore \2 \1", effect)
        effect = effect.replace("Heals all HP", "Full HP recovery")
        effect = effect.replace("Prevents ", "Guards against ").replace("Cures ", "Removes ")
        return "[" + effect.replace("/", " / ") + "]"
    if name in _NOTES:
        return _NOTES[name]
    raise ValueError(f"Unreviewed offline card: {name}")


def offline_catalog(rows: list[dict]) -> list[dict]:
    """Keep the original fingerprint for matching translated cards by game and ID."""
    return [
        {
            **row,
            "description": _summary(row),
            "source_hash": hashlib.sha256(row["description"].encode("utf-8")).hexdigest()[:16],
        }
        for row in rows
    ]
