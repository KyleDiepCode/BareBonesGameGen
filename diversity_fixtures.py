"""Frozen toy-game fixtures, v1. Hypotheses are not assertions of semantic truth.
No published titles or LLM-generated labels. Keep these unchanged for the study.
"""
BASE = "In a solo turn-based run, draw five cards each turn and spend three renewable energy to play them against enemies. Encounters offer cards to add to the deck. Health persists between encounters; defeat the final enemy before health runs out."
PARAPHRASES = [
    "Play a solitary run in discrete turns. Each turn supplies five drawn cards and three refreshed energy to use cards against foes. Fight rewards expand the deck. Carry remaining health into the next fight and beat the last foe before losing all health.",
    "A single player fights through a run using cards. Turn starts draw five cards and renew three energy; playing cards spends energy. Encounters award additions to the deck. Retain health across encounters and defeat the final enemy without exhausting it.",
    "Across a solo run of enemy encounters, turns begin with a five-card draw and three restored energy. Pay energy to play cards. Add awarded cards after encounters. Health does not refresh between fights, and victory requires beating the final enemy before health reaches zero.",
    "The objective is to finish the final enemy in a one-player run without depleting persistent health. On each turn draw five cards, refresh energy to three, and spend it on cards against enemies. Encounter rewards provide new deck cards.",
    "Build a deck during a solo sequence of battles. Draw five cards and refill three energy at each turn, spending energy to play cards against enemies. Add encounter reward cards to the deck. Health carries over; survive to defeat the final enemy.",
    "One player completes a run by defeating its last enemy while health remains. Battles use turns: draw five cards and restore three energy each turn, then pay energy for cards. Encounters let the player add deck cards, but do not reset health.",
    "Enemy fights form a solo run with persistent health and a final enemy to defeat before health is gone. Each turn restores three energy and draws five cards. Cards cost that energy to play; encounter rewards enlarge the deck.",
    "Take turns against enemies in a single-player run, drawing five cards and regaining three energy every turn. Spend energy to use cards. Add cards earned from encounters. Keep health across fights and win by defeating the final enemy before it is depleted.",
    "A solitary player must beat a run's final enemy before losing persistent health. Five cards are drawn per turn and three energy renews per turn to pay for card plays. Encounter rewards add cards to the player's deck.",
    "Turns in a solo enemy run provide three fresh energy and a draw of five cards. Card plays consume energy. Encounters reward deck additions. Remaining health carries between encounters, and the final enemy must be defeated before it runs out.",
]
VARIATIONS = [
    "Unused energy carries into the next turn.", "A card can be removed from the deck after an encounter.",
    "One potion restores health once per run.", "Every third turn draws an extra card.",
    "An enemy shows its next action before the player chooses cards.", "The player may discard one card to gain energy.",
    "Playing two defense cards makes the next attack cost less.", "Rewards offer a choice of cards instead of a fixed card.",
    "A curse remains in the deck until a healing encounter.", "A player can spend health to play a card without energy.",
]
FAMILY = [
    "After each battle choose one of three cards; remove cards at limited rest stops.",
    "Arrange cards in a queue and resolve the queue after ending a turn.",
    "Move between board cells using cards; enemy attacks target cells.",
    "Combine two matching cards into an upgraded card instead of taking a reward.",
    "Cards that were not played become enemy armor next turn.",
    "Use one shared energy pool across two controlled fighters.",
    "Cards age in hand, becoming stronger but costing health when held too long.",
    "Choose branching encounters with publicly visible enemy intentions.",
    "Use a separate discard pile that can be spent to prevent damage.",
    "Draft temporary cards that disappear after the next encounter.",
]
BROAD = [
    "Two players alternate moving pieces on a square grid with complete information. Different pieces have fixed movement rules. Capture the opposing leader to win; no randomness or resources are used.",
    "A solo real-time platformer uses gravity, running and variable-height jumps. Reach the exit through moving platforms; falling returns the player to a checkpoint.",
    "Players press buttons in time with a fixed sequence of musical beats. Accurate timing builds a combo and misses reduce health. Finish the track with health remaining.",
    "Build machines and conveyor routes in real time. Machines consume mined resources and electricity to produce components. Meet an escalating production quota while balancing power and supply.",
    "Players hold secret roles and discuss evidence before voting to eliminate a suspect. A hidden opposing team removes one player each night. Deduce roles and eliminate the opposing team to win.",
    "A solo turn-based deck run draws five cards and three energy per turn. Cards defeat enemies and encounters add cards. Health persists until the final enemy is defeated or health runs out.",
    "Rotate and place falling blocks in real time to fill horizontal rows. Complete rows disappear and grant points. Stack height increases pressure; survive until the target score.",
    "A solo deterministic logic puzzle fills cells with numbers under row, column and region constraints. All clues are visible and there is no time limit. Complete every cell without violating constraints.",
    "Two players alternate blind bids for limited goods, then trade openly. Money spent cannot be reused. Earn the most value from completed sets after a fixed number of rounds.",
    "Steer a vehicle in real time, accelerating, braking and turning around a closed track. Tires lose traction at high cornering speed. Complete laps faster than opponents without leaving the course.",
]
SIMILAR_WORDS = [
    "Route light through fixed mirrors to power a door. Rotate mirrors in discrete turns; all paths are visible. Open the door using a limited energy budget.",
    "In real time, jump between light-powered mirrors before their energy expires. Gravity pulls the player down. Reach the door while avoiding falling.",
    "Bid hidden energy on mirror cards. The highest bid obtains a mirror; form sets of matching light colors to score. The door marks the final scoring round.",
    "Players secretly choose a light or mirror role. Spend energy to reveal claims about a locked door, then vote to remove the player hiding its key.",
    "Press left or right mirror buttons in rhythm with light pulses. Correct timing adds energy and errors remove energy. Keep energy above zero until the door opens at the end of the sequence.",
    "Move mirrors on a fully visible grid in alternating turns. A mirror captures another by reflecting light onto its cell. Capture the opponent's door piece to win; energy is not a consumable.",
    "Build an automated network of mirrors carrying light energy to factories. Factories consume energy to produce door components. Meet production quotas with limited mirror stock.",
    "Draw mirror cards each turn and spend replenishing energy to play them against light enemies. Add reward cards between encounters and retain health. Defeat the door guardian.",
    "Collect light energy while steering a mirror vehicle around a track. Spend energy for speed and brake for corners. Reach the door finish line before the opposing vehicle.",
    "Fill a grid with numbered mirrors so each row has a fixed total light energy. The clues are complete and nothing moves over time. All row and column constraints must hold to unlock the door.",
]

def collections():
    broad=[{"id":f"F-{i}","description":text} for i,text in enumerate(BROAD)]
    return {
        "A_identical":[{"id":f"A-{i}","description":BASE} for i in range(10)],
        "B_paraphrased":[{"id":f"B-{i}","description":text} for i,text in enumerate(PARAPHRASES)],
        "C_cosmetic":[{"id":f"C-{i}","title":f"Title {i}","theme":["space","forest","ocean","desert","city"][i%5],"characters":[f"Hero {i}"],"presentation":f"Palette {i}","description":BASE} for i in range(10)],
        "D_minor_mechanics":[{"id":f"D-{i}","description":BASE+" "+text} for i,text in enumerate(VARIATIONS)],
        "E_same_family":[{"id":f"E-{i}","description":BASE+" "+text} for i,text in enumerate(FAMILY)],
        "F_broad":broad,
        "G_shared_vocabulary":[{"id":f"G-{i}","description":text} for i,text in enumerate(SIMILAR_WORDS)],
        "H_key_order":[dict(reversed(list(game.items()))) for game in broad],
        "H_sentence_order":[{"id":game["id"],"description":". ".join(reversed(game["description"].rstrip('.').split('. ')))+'.'} for game in broad],
        "H_extra_detail":[{**game,"description":game["description"]+" Players make choices according to the stated rules; the stated objective determines the end of play."} for game in broad],
    }
