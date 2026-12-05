"""Figures for the English-pivot analysis. Reads results/rq_en_results.json (+ roundtrip_results.json).

  results/en_rq1_strength.png      claim strength by group, narrow and broad filter, 95% bootstrap CI
  results/en_rq2_conditions.png    share of documents with each condition, overall and per bundle
  results/en_preservation.png      Korean-lexicon vs English-lexicon labels on the same sentence; round trip
Labels are in English (no Korean font is needed to run this).
"""
import json, pathlib

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

OUT = pathlib.Path(__file__).parent.parent / 'results'
INK, MUTED, GRID = '#17212b', '#5b6670', '#e3e6e9'
GROUP = {'abstract': ('Paper abstracts (original English)', '#257de0'), 'body': ('Article bodies (KO→EN)', '#f47230'), 'title': ('Article titles (KO→EN)', '#00b894')}
SEQ = LinearSegmentedColormap.from_list('blue', ['#f3f7fd', '#bcd6f6', '#6ea8ea', '#257de0', '#124a8f'])
STRENGTH = [('direct', 'Direct cause'), ('possible', 'Possible / probable'), ('association', 'Association'), ('none', 'No relation'), ('uncoded', 'No strength cue')]
COND = [('population', 'Population'), ('dose', 'Dose'), ('duration', 'Duration'), ('design', 'Study design'), ('sample_size', 'Sample size'), ('limitation', 'Limitation')]
BUNDLE = [('NAION', 'NAION'), ('PANCREATITIS', 'Pancreatitis'), ('SUICIDALITY', 'Suicidality'), ('GASTROPARESIS', 'Gastroparesis')]
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': INK, 'axes.labelcolor': MUTED, 'xtick.color': MUTED, 'ytick.color': INK,
                     'axes.edgecolor': GRID, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.spines.left': False, 'figure.dpi': 200, 'savefig.bbox': 'tight'})


def rq1(res):
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8), sharey=True)
    for ax, (name, title) in zip(axes, (('narrow', 'Narrow filter (main): drug name + diagnosis name'), ('broad', 'Broad filter (sensitivity): + "GLP-1", "obesity drug", "blindness"'))):
        r = res['rq1'][name]
        h = 0.26
        for j, (g, (label, color)) in enumerate(GROUP.items()):
            n = r[g]['n_claims']
            if not n:
                ax.barh(0, 0, height=h, color=color, label=f'{label}, n=0 claim sentences')
                continue
            for i, (k, _) in enumerate(STRENGTH):
                y = i + (j - 1) * (h + 0.02)
                v = 100 * r[g][k] / n if n else 0
                ax.barh(y, v, height=h, color=color, label=f'{label}, n={n} claim sentences' if i == 0 else None, zorder=2)
                lo, hi = r[g]['ci'][k]
                if lo is not None:
                    ax.plot([100 * lo, 100 * hi], [y, y], color=INK, lw=0.9, zorder=3, solid_capstyle='butt')
                ax.text((100 * hi if hi is not None else v) + 1.2, y, f'{v:.0f}%', va='center', ha='left', fontsize=8, color=INK)
        ax.set_yticks(range(len(STRENGTH)), [s for _, s in STRENGTH])
        ax.set_ylim(len(STRENGTH) - 0.5, -0.5)
        ax.set_xlim(0, 100)
        ax.set_xlabel('% of claim sentences (line = 95% bootstrap CI over documents)')
        ax.xaxis.grid(True, color=GRID, lw=0.8, zorder=0)
        ax.tick_params(length=0)
        ax.set_title(title, loc='left', fontsize=10.5, color=INK)
        ax.legend(loc='upper left', bbox_to_anchor=(0, -0.14), frameon=False, fontsize=8.5)
    fig.suptitle('RQ1. Claim strength with one English lexicon', x=0.01, ha='left', fontsize=13, fontweight='bold')
    fig.tight_layout()
    fig.savefig(OUT / 'en_rq1_strength.png')
    plt.close(fig)


def rq2(res, field):
    r = res['rq2'][field]
    panels = [('All bundles', r['overall'])] + [(lab, r['per_bundle'][b]) for b, lab in BUNDLE]
    fig, axes = plt.subplots(1, len(panels), figsize=(13.5, 3.9), sharey=True)
    for ax, (title, d) in zip(axes, panels):
        m = np.array([[100 * d[g][k] / d[g]['n'] if d[g]['n'] else np.nan for g in GROUP] for k, _ in COND])
        ax.imshow(m, cmap=SEQ, vmin=0, vmax=100, aspect='auto')
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                if not np.isnan(m[i, j]):
                    ax.text(j, i, f'{m[i, j]:.0f}', ha='center', va='center', fontsize=9, color='white' if m[i, j] >= 55 else INK)
        ax.set_xticks(range(3), [f'Abstract\nn={d["abstract"]["n"]}', f'Body\nn={d["body"]["n"]}', f'Title\nn={d["title"]["n"]}'], fontsize=8.5)
        ax.set_yticks(range(len(COND)), [c for _, c in COND])
        ax.set_xticks(np.arange(-.5, 3), minor=True)
        ax.set_yticks(np.arange(-.5, len(COND)), minor=True)
        ax.grid(which='minor', color='white', lw=2)
        ax.tick_params(which='both', length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ax.set_title(title, fontsize=10.5, color=INK)
    fig.suptitle('RQ2. % of documents that state each condition (one English lexicon; darker = more)', x=0.01, ha='left', fontsize=13, fontweight='bold')
    fig.tight_layout()
    fig.savefig(OUT / 'en_rq2_conditions.png')
    plt.close(fig)


def preservation(res, rt):
    p = res['preservation']['by_unit']['all']
    rows = [('Korean lexicon on source vs\nEnglish lexicon on translation', p['selected'], '#257de0')]
    if rt:
        rows.append(('Korean lexicon on source vs\nKorean lexicon on round trip (KO→EN→KO)', rt['all'], '#f47230'))
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.2), gridspec_kw={'width_ratios': [1.15, 1]})
    ax = axes[0]
    metrics = [('Same claim-filter decision\n(all sentences)', lambda x: (x['n_all'] - x['claim_filter'].get('ko_only', x['claim_filter'].get('source_only')) - x['claim_filter'].get('en_only', x['claim_filter'].get('roundtrip_only')), x['n_all'])),
               ('Same strength category\n(sentences both sides call a claim)', lambda x: (x['strength_on_shared_claims']['agree'], x['strength_on_shared_claims']['n']))]
    h = 0.34
    for j, (label, d, color) in enumerate(rows):
        d = {**d, 'n_all': d['strength_all_units']['n']}
        for i, (_, f) in enumerate(metrics):
            a, n = f(d)
            y = i + (j - (len(rows) - 1) / 2) * (h + 0.03)
            ax.barh(y, 100 * a / n, height=h, color=color, label=label if i == 0 else None, zorder=2)
            ax.text(100 * a / n + 1.2, y, f'{100 * a / n:.0f}%  ({a}/{n})', va='center', fontsize=8.5)
    ax.set_yticks(range(len(metrics)), [m for m, _ in metrics])
    ax.invert_yaxis()
    ax.set_xlim(0, 118)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel('% agreement')
    ax.xaxis.grid(True, color=GRID, lw=0.8, zorder=0)
    ax.tick_params(length=0)
    ax.legend(loc='upper center', bbox_to_anchor=(0.45, -0.2), frameon=False, fontsize=8.5, ncol=1)
    ax.set_title('How often do the two measurements agree?', loc='left', fontsize=10.5)
    ax = axes[1]
    s = p['selected']['strength_on_shared_claims']
    m = np.array(s['rows_ko_cols_en'])
    lab = ['Direct', 'Possible', 'Assoc.', 'None', 'No cue']
    ax.imshow(m, cmap=SEQ, vmin=0, vmax=max(1, m.max()), aspect='auto')
    for i in range(5):
        for j in range(5):
            ax.text(j, i, str(m[i, j]), ha='center', va='center', fontsize=9.5, color='white' if m[i, j] >= 0.55 * m.max() else INK, fontweight='bold' if i == j else 'normal')
    ax.set_xticks(range(5), lab)
    ax.set_yticks(range(5), lab)
    ax.set_xlabel('English lexicon on the translation')
    ax.set_ylabel('Korean lexicon on the source')
    ax.set_xticks(np.arange(-.5, 5), minor=True)
    ax.set_yticks(np.arange(-.5, 5), minor=True)
    ax.grid(which='minor', color='white', lw=2)
    ax.tick_params(which='both', length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title(f'Strength labels of the same {s["n"]} claim sentences (diagonal = same)', loc='left', fontsize=10.5)
    fig.suptitle('Does the translation keep what the lexicon reads?', x=0.01, ha='left', fontsize=13, fontweight='bold')
    fig.tight_layout()
    fig.savefig(OUT / 'en_preservation.png')
    plt.close(fig)


def main(field='conditions'):
    res = json.loads((OUT / 'rq_en_results.json').read_text(encoding='utf-8'))
    f = OUT / 'roundtrip_results.json'
    rt = json.loads(f.read_text(encoding='utf-8')) if f.exists() else None
    rq1(res)
    rq2(res, res.get('main_condition_lexicon', field))
    preservation(res, rt)
    print('figures written to', OUT)


if __name__ == '__main__':
    main()
