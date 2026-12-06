"""My (Claude's) blind labels for pool focus_1994a044, written before seeing Nikhil's. Rules: docs/labelling_guide.md."""
import json
from pathlib import Path
Q, H, A, V, C, P, O, N = "question", "how_to_advice", "advertising", "vague_reference", "cut_off", "page_text", "off_topic", "no_detail"
L = {
 1:H,2:"good",3:C,4:Q,5:N,6:A,7:C,8:N,9:V,10:N,11:N,12:A,13:H,14:O,15:C,16:A,17:V,18:H,19:A,20:N,21:H,22:"good",23:N,24:N,25:H,
 26:N,27:H,28:V,29:A,30:A,31:N,32:V,33:C,34:V,35:V,36:V,37:O,38:V,39:C,40:"good",41:V,42:C,43:V,44:C,45:V,46:O,47:V,48:H,49:A,50:H,
 51:V,52:O,53:V,54:H,55:V,56:Q,57:O,58:V,59:N,60:A,61:N,62:V,63:O,64:A,65:H,66:N,67:V,68:A,69:V,70:V,71:A,72:A,73:O,74:V,75:N,
 76:O,77:V,78:Q,79:N,80:Q,81:C,82:"good",83:N,84:C,85:V,86:O,87:N,88:O,89:N,90:O,91:N,92:A,93:O,94:C,95:V,96:O,97:O,98:A,99:O,100:C,
 101:V,102:H,103:O,104:H,105:O,106:H,107:N,108:N,109:C,110:N,111:N,112:V,113:A,114:V,115:V,116:V,117:N,118:A,119:V,120:A,121:C,122:N,123:H,124:Q,125:A,
 126:V,127:O,128:V,129:H,130:"good",131:N,132:A,133:"good",134:O,135:V,136:A,137:N,138:Q,139:N,140:H,141:Q,142:V,143:"good",144:N,145:O,146:C,147:H,148:N,149:V,150:N,
}
assert sorted(L) == list(range(1, 151))
out = {"labeller": "claude", "pool_id": "focus_1994a044", "guide_version": 1, "note": "blind labels by Claude; strict reading of the guide",
       "labels": [{"id": f"f_{n:04d}", "label": "good" if v == "good" else "bad", "bad_reason": None if v == "good" else v} for n, v in sorted(L.items())]}
Path(__file__).with_name("labels_claude.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(sum(1 for v in L.values() if v == "good"), "good of", len(L))
