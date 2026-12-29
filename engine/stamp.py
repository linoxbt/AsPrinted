"""The only place a stamp is decided. No model output reaches this file."""
import json
from pathlib import Path

LIMITS = json.loads((Path(__file__).parent / "limits.json").read_text())
VERIFIED, REPAIRED, EYES = "Verified", "Repaired", "Needs your eyes"


def stamp(measured, repaired, limits=LIMITS):
    first_page = measured["page_one"]
    if first_page is None:
        return EYES, ["This file has no hidden picture to check against."]
    why = []
    if first_page["picture_dark_pct"] < limits["min_picture_dark_pct"]:
        why.append("The hidden picture is almost blank, so a match proves nothing.")
    if first_page["score"] < limits["min_score"]:
        why.append(f"Picture match {first_page['score']} is under {limits['min_score']}.")
    if first_page["weakest_area"] is None:
        why.append("No area of page one has enough on it to compare, area by area.")
    elif first_page["weakest_area"] < limits["min_weakest_area"]:
        why.append(f"One area of page one matches only {first_page['weakest_area']}.")
    cap = limits["max_collision_pct_repaired" if repaired else "max_collision_pct_verified"]
    if measured["collision_pct"] > cap:
        why.append(f"{measured['collision_pct']}% of words sit on top of other words.")
    if measured["covered_pct"] > limits["max_covered_pct"]:
        why.append(f"{measured['covered_pct']}% of words sit behind a picture.")
    lost = measured["words_lost"]
    if lost is None:
        why.append("The text stored in the file could not be read, so lost words can't be ruled out.")
    elif 100 * lost["missing"] / max(1, lost["stored"]) > limits["max_lost_words_pct"]:
        why.append(f"{lost['missing']} of {lost['stored']} stored words are missing, such as {', '.join(lost['examples'][:4])}.")
    return (EYES, why) if why else (REPAIRED if repaired else VERIFIED, [])
