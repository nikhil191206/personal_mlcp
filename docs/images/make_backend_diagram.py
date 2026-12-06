"""Draws docs/images/backend_pipeline.png (black and white system design of the backend).
Run: python docs/images/make_backend_diagram.py
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(18, 11.6), dpi=150)
ax.set_xlim(0, 18)
ax.set_ylim(0, 11.6)
ax.axis("off")
INK = "#1a1a1a"
NL = "\n"


def box(x, y, w, h, text, dashed=False, size=12, bold=False, lw=1.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.18", fc="white", ec=INK, lw=lw,
                                ls=(0, (5, 3)) if dashed else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=INK,
            fontweight="bold" if bold else "normal", linespacing=1.35)


def arrow(x1, y1, x2, y2, dashed=False):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.6, ls=(0, (5, 3)) if dashed else "-", shrinkA=0, shrinkB=0))


def note(x, y, text, size=10.5):
    ax.text(x, y, text, ha="center", va="center", fontsize=size, color=INK, style="italic", linespacing=1.3)


ax.text(9, 11.2, "Backend pipeline", ha="center", fontsize=22, fontweight="bold", color=INK)

# ---- main row ----
Y, H, W = 8.2, 1.2, 1.8
xs = [0.5, 2.65, 4.8, 6.95, 9.1, 11.25, 13.4]
names = ["Source list", "Compliance" + NL + "gate", "Collect" + NL + "pages", "Extract" + NL + "facts", "Remove" + NL + "names",
         "Filter", "Group" + NL + "stories"]
for x, t in zip(xs, names):
    box(x, Y, W, H, t, bold=True, size=12.5)
for a, b in zip(xs[:-1], xs[1:]):
    arrow(a + W, Y + H / 2, b, Y + H / 2)
box(15.65, Y, 1.8, H, "Output" + NL + "files", bold=True, size=12.5)
arrow(13.4 + W, Y + H / 2, 15.65, Y + H / 2)
note(3.55, 9.75, "checks robots.txt, terms," + NL + "3 second wait", 10)

# optional model
box(8.6, 9.85, 5.2, 0.7, "Fact scoring model (optional, off by default)", dashed=True, size=11)
arrow(10.0, 9.85, 10.0, 9.4, dashed=True)
arrow(12.15, 9.85, 12.15, 9.4, dashed=True)

# ---- refused branch ----
arrow(3.55, Y, 3.55, 7.15)
note(4.55, 7.65, "site refused us")
box(1.9, 6.2, 3.3, 0.95, "Never opened." + NL + "Record the reason", size=11.5)
arrow(5.2, 6.67, 6.6, 6.67)
box(6.6, 6.2, 3.3, 0.95, "Switch to other allowed" + NL + "sources (labelled)", size=11.5)
arrow(8.25, 7.15, 8.25, Y)
note(9.05, 7.7, "joins here", 10)

# ---- blocked-website pipeline ----
ax.add_patch(FancyBboxPatch((0.5, 2.45), 15.4, 3.15, boxstyle="round,pad=0.02,rounding_size=0.2", fc="#f4f4f4", ec=INK, lw=1.8))
ax.text(0.8, 5.28, "Blocked-website pipeline", fontsize=14, fontweight="bold", color=INK, va="center")
arrow(3.55, 6.2, 3.55, 5.62)
bx = [0.75, 3.35, 5.95, 8.55, 11.15, 13.55]
bw = [2.35, 2.35, 2.35, 2.35, 2.1, 2.1]
bt = ["SEC filings" + NL + "(official)", "Search the company" + NL + "and its headlines", "Access check" + NL + "for each website",
      "Allowed: read it" + NL + "Not allowed: headline" + NL + "and link only", "Merge copies" + NL + "of the same story",
      "Person marks" + NL + "Correct or Wrong"]
for x, wd, t in zip(bx, bw, bt):
    box(x, 3.1, wd, 1.45, t, size=11)
for i in range(len(bx) - 1):
    arrow(bx[i] + bw[i], 3.82, bx[i + 1], 3.82)
note(8.2, 2.75, "Never opens the blocked website. Shows where each fact came from and why other pages were not read.", 11)

# ---- find more sources ----
box(10.9, 6.2, 4.7, 0.95, "Find more sources: search, access check," + NL + "trust score, shortlist, a person adds",
    size=10.5, dashed=True)
arrow(13.25, 6.2, 13.25, 5.62, dashed=True)

# ---- bottom ----
box(0.5, 0.35, 11.2, 1.1, "Databricks storage (Unity Catalog Volume)" + NL + "raw, clean, facts, output, blocked, reviews, settings, logs",
    size=12, lw=2.2)
box(12.6, 0.35, 5.0, 1.1, "Website, reports" + NL + "and one-pagers", size=12.5, bold=True, lw=2.2)
arrow(11.7, 0.9, 12.6, 0.9)
arrow(16.55, Y, 16.55, 1.5)
arrow(6.0, 2.45, 6.0, 1.45)
arrow(11.0, 2.45, 11.0, 1.45)
fig.savefig("docs/images/backend_pipeline.png", bbox_inches="tight", facecolor="white")
print("ok")
