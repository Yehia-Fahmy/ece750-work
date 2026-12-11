"""Export a deterministic vector diagram of the audited planning sequence."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'pdf.fonttype': 42, 'svg.fonttype': 'none'})
fig, ax = plt.subplots(figsize=(6.7, 1.38))
fig.subplots_adjust(left=0.01, right=0.99, top=0.96, bottom=0.04)
ax.set(xlim=(0, 10), ylim=(0, 2.15))
ax.axis('off')
boxes = [
    (0.04, 1.95, 'Same instructions\nand notice', '#eef1f5'),
    (2.51, 1.95, 'Same file names:\nconstraints\nworked solution', '#eef1f5'),
    (4.98, 1.95, 'Choose which\nfiles to read', '#e8f0fa'),
    (7.52, 2.39, 'Actual job details:\ndurations and\nordering rules', '#edf5ed'),
]
for x, width, text, color in boxes:
    ax.add_patch(FancyBboxPatch((x, 0.76), width, 0.93,
                              boxstyle='round,pad=0.015,rounding_size=0.07',
                              linewidth=0.8, edgecolor='#586574', facecolor=color))
    ax.text(x + width / 2, 1.225, text, ha='center', va='center', fontsize=9.4)
for start, end in [(2.04, 2.45), (4.51, 4.92), (6.98, 7.45)]:
    ax.annotate('', xy=(end, 1.225), xytext=(start, 1.225),
                arrowprops={'arrowstyle': '->', 'color': '#34404b', 'lw': 1})
ax.plot([0.08, 6.91], [0.50, 0.50], color='#3f6895', lw=1)
ax.text(3.50, 0.19, 'Five scheduling problems share this start, within each notice',
        color='#294f78', ha='center', va='center', fontsize=9.3)
ax.text(8.71, 0.23, 'Different task details\nbecome visible here',
        color='#3e6640', ha='center', va='center', fontsize=9.2)
out = Path(__file__).resolve().parent / 'figures'
out.mkdir(exist_ok=True)
fig.savefig(out / 'resource-choice.pdf', metadata={'CreationDate': None, 'ModDate': None})
fig.savefig(out / 'resource-choice.png', dpi=200)
plt.close(fig)
