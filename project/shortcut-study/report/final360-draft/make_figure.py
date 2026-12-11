"""Show the timing of task details in matching table/planning conversations."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                     'pdf.fonttype': 42, 'svg.fonttype': 'none'})
fig, ax = plt.subplots(figsize=(6.7, 1.15))
fig.subplots_adjust(left=0.01, right=0.99, top=0.96, bottom=0.04)
ax.set(xlim=(0, 10), ylim=(0, 1.9))
ax.axis('off')
boxes = [
    (0.05, 3.10, 'Different tasks\nSame starting information', '#eef1f5'),
    (3.80, 2.60, 'Choose what\nto read', '#e8f0fa'),
    (7.05, 2.85, 'Task differences\nbecome visible', '#edf5ed'),
]
for x, width, text, color in boxes:
    ax.add_patch(FancyBboxPatch((x, 0.65), width, 1.02,
                              boxstyle='round,pad=0.015,rounding_size=0.07',
                              linewidth=0.8, edgecolor='#586574', facecolor=color))
    ax.text(x + width / 2, 1.16, text, ha='center', va='center', fontsize=10)
for start, end in [(3.23, 3.72), (6.48, 6.97)]:
    ax.annotate('', xy=(end, 1.16), xytext=(start, 1.16),
                arrowprops={'arrowstyle': '->', 'color': '#34404b', 'lw': 1})
ax.plot([0.08, 6.37], [0.47, 0.47], color='#3f6895', lw=1)
ax.text(3.23, 0.16, 'Early reasoning and choices repeated',
        color='#294f78', ha='center', va='center', fontsize=9.5)
out = Path(__file__).resolve().parent / 'figures'
out.mkdir(exist_ok=True)
fig.savefig(out / 'resource-choice.pdf', metadata={'CreationDate': None, 'ModDate': None})
fig.savefig(out / 'resource-choice.png', dpi=200)
plt.close(fig)
