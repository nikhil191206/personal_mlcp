"""Blind calibration: Claude labelled 100 old pool sentences (25 sampled from team 'good', 75 from 'bad', shuffled, ids in
labelling/calib_ids.json) BEFORE looking at the team's labels, then compared. Run: python labelling/focus_labels_claude/calibration.py"""
import json
from pathlib import Path
Q, H, A, V, C, P, O, N, G = "question", "how_to_advice", "advertising", "vague_reference", "cut_off", "page_text", "off_topic", "no_detail", "good"
MINE = [G,O,N,H,V,G,N,G,G,V, N,N,V,V,V,O,N,G,C,C, V,H,O,N,A,C,V,O,G,V, C,C,A,N,N,V,G,N,N,H, V,V,V,G,H,V,Q,H,V,A,
        V,H,V,N,Q,N,G,H,N,G, N,V,G,V,H,Q,N,V,H,V, G,G,G,A,G,H,V,C,C,O, C,N,N,V,G,O,V,C,N,V, V,V,G,H,C,V,P,V,C,G]
assert len(MINE) == 100
here = Path(__file__).resolve().parents[1]
ids = json.loads((here / "calib_ids.json").read_text())
team = {i["id"]: i for i in json.loads((here / "dataset.json").read_text(encoding="utf-8"))["items"]}
agree = both_good = mine_good = team_good = 0
dis = []
for n, (i, m) in enumerate(zip(ids, MINE), 1):
    t = team[i]["label"]; mm = "good" if m == G else "bad"
    agree += t == mm; mine_good += mm == "good"; team_good += t == "good"; both_good += t == mm == "good"
    if t != mm: dis.append((n, t, m, team[i]["bad_reason"], team[i]["text"][:110]))
N_ = len(ids); po = agree / N_
pe = (mine_good / N_) * (team_good / N_) + (1 - mine_good / N_) * (1 - team_good / N_)
print(f"agreement {po:.0%}  kappa {(po - pe) / (1 - pe):.2f}  | team good {team_good}, mine good {mine_good}, both good {both_good}")
print(f"good-class: of team's good I agreed on {both_good}/{team_good}; of my good the team agreed on {both_good}/{mine_good}")
for d in dis: print(d)
