"""Figures for the English-pivot analysis. Reads results/rq_en_results.json (+ roundtrip_results.json).

  results/en_rq1_strength.png      claim strength by group, narrow and broad filter, 95% bootstrap CI
  results/en_rq2_conditions.png    share of documents with each condition, overall and per bundle
  results/en_preservation.png      Korean-lexicon vs English-lexicon labels on the same sentence; round trip
  results/en_rq1_sensitivity.png   body minus abstract (direct / association / hedge) per ruler and sensitivity run (2026-12-09)
  results/en_rq3_clusters.png      cluster x bundle table (merged bundles), full text and topic words removed (2026-12-09)
2026-12-09: reads the rerun layout (res['main'][...], three rulers lex / svm / bert, merged bundles).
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
BUNDLE_LABEL = {'NAION': 'NAION', 'GI': 'GI (gastroparesis + pancreatitis)', 'PANCREATITIS': 'Pancreatitis', 'SUICIDALITY': 'Suicidality', 'GASTROPARESIS': 'Gastroparesis'}
RULER = [('lex', 'English lexicon'), ('svm', 'SVM (Yu 2019)'), ('bert', 'BERT (Yu 2019)')]
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10, 'text.color': INK, 'axes.labelcolor': MUTED, 'xtick.color': MUTED, 'ytick.color': INK,
                     'axes.edgecolor': GRID, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.spines.left': False, 'figure.dpi': 200, 'savefig.bbox': 'tight'})


def rq1(res):
    fig, axes = plt.subplots(1, 3, figsize=(17, 5.6), sharey=True)
    for ax, (ruler, title) in zip(axes, RULER):
        r = res['main']['rq1'][ruler]['narrow']
        h = 0.26
        for j, (g, (label, color)) in enumerate(GROUP.items()):
            n = r[g]['n_claims']
            if not n:
                ax.barh(0, 0, height=h, color=color, label=f'{label}, n=0 claim sentences')
                continue
            for i, (k, _) in enumerate(STRENGTH + [('hedge', '')]):
                y = i + (0.25 if k == 'hedge' else 0) + (j - 1) * (h + 0.02)
                v = 100 * r[g][k] / n if n else 0
                ax.barh(y, v, height=h, color=color, label=f'{label}, n={n} claim sentences' if i == 0 else None, zorder=2)
                lo, hi = r[g]['ci'][k]
                if lo is not None:
                    ax.plot([100 * lo, 100 * hi], [y, y], color=INK, lw=0.9, zorder=3, solid_capstyle='butt')
                ax.text((100 * hi if hi is not None else v) + 1.2, y, f'{v:.0f}%', va='center', ha='left', fontsize=8, color=INK)
        ax.set_yticks(list(range(len(STRENGTH))) + [len(STRENGTH) + 0.25], [s for _, s in STRENGTH] + ['Hedge word present\n(counted separately)'])
        ax.axhline(len(STRENGTH) - 0.38, color=MUTED, lw=0.8, ls=(0, (3, 3)))
        ax.set_ylim(len(STRENGTH) + 0.8, -0.5)
        ax.set_xlim(0, 100)
        ax.set_xlabel('% of claim sentences (line = 95% bootstrap CI over documents)')
        ax.xaxis.grid(True, color=GRID, lw=0.8, zorder=0)
        ax.tick_params(length=0)
        ax.set_title(title, loc='left', fontsize=10.5, color=INK)
        ax.legend(loc='upper left', bbox_to_anchor=(0, -0.12), frameon=False, fontsize=8.5)
    fig.suptitle('RQ1. Claim strength under three rulers (narrow claim filter; same sentences)', x=0.01, ha='left', fontsize=13, fontweight='bold')
    fig.tight_layout()
    fig.savefig(OUT / 'en_rq1_strength.png')
    plt.close(fig)


def rq2(res, field):
    r = res['main']['rq2'][field]
    panels = [('All bundles', r['overall'])] + [(BUNDLE_LABEL.get(b, b), r['per_bundle'][b]) for b in sorted(r['per_bundle'])]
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
    rows = [('Korean lexicon on source  vs  English lexicon on translation\n(translation + lexicon difference)', p['selected']['strength_on_shared_claims'], '#257de0'),
            ('Same, with the first MADLAD beam instead of the LaBSE-selected candidate', p['first_beam']['strength_on_shared_claims'], '#00b894')]
    if rt:
        rows.append(('Korean lexicon on source  vs  Korean lexicon on round trip KO→EN→KO\n(translation only, two passes)', rt['all']['strength_on_shared_claims'], '#f47230'))
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.4), gridspec_kw={'width_ratios': [1.15, 1]})
    ax = axes[0]
    for j, (label, d, color) in enumerate(rows):
        v = 100 * d['agree'] / d['n']
        ax.barh(j, v, height=0.5, color=color, label=label, zorder=2)
        ax.text(v + 1.2, j, f"{v:.0f}%  ({d['agree']}/{d['n']}, kappa {d['kappa']:.2f})", va='center', fontsize=8.5)
    ax.set_yticks([])
    ax.set_ylim(len(rows) - 0.4, -0.6)
    ax.set_xlim(0, 125)
    ax.set_xticks(range(0, 101, 20))
    ax.set_xlabel('% of claim sentences with the same strength category')
    ax.xaxis.grid(True, color=GRID, lw=0.8, zorder=0)
    ax.tick_params(length=0)
    ax.legend(loc='upper left', bbox_to_anchor=(0, -0.2), frameon=False, fontsize=8.5, ncol=1)
    ax.set_title('Same strength label on both sides?', loc='left', fontsize=10.5)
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


def sensitivity(res):
    runs = [('main', 'Main (merged bundles)', res['main'])] + [(k, lab, res['sensitivity'][k]) for k, lab in
            (('no_gastroparesis', 'Without gastroparesis'), ('within_90_days', 'Articles <= 90 days after a paper'), ('original_bundles', 'Four original bundles'))]
    keys = [('direct', 'Direct cause'), ('association', 'Association'), ('hedge', 'Hedge word')]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8), sharey=True)
    colors = {'lex': '#257de0', 'svm': '#00b894', 'bert': '#f47230'}
    for ax, (k, title) in zip(axes, keys):
        for i, (_, lab, run) in enumerate(runs):
            for j, (ruler, rl) in enumerate(RULER):
                if k == 'hedge' and ruler != 'lex':
                    continue
                d = run['rq1'][ruler]['narrow']['body_minus_abstract'].get(k)
                if not d:
                    continue
                y = i + (j - 1) * 0.24
                ax.plot([100 * d['ci'][0], 100 * d['ci'][1]], [y, y], color=colors[ruler], lw=1.6)
                ax.plot(100 * d['diff'], y, 'o', color=colors[ruler], ms=5, label=rl if i == 0 else None)
        ax.axvline(0, color=MUTED, lw=0.8)
        ax.set_yticks(range(len(runs)), [lab for _, lab, _ in runs])
        ax.set_ylim(len(runs) - 0.5, -0.6)
        ax.set_xlabel('Body minus abstract (%p, 95% bootstrap CI)')
        ax.xaxis.grid(True, color=GRID, lw=0.8)
        ax.tick_params(length=0)
        ax.set_title(title, loc='left', fontsize=10.5)
    axes[0].legend(loc='upper left', bbox_to_anchor=(0, -0.16), frameon=False, ncol=3, fontsize=8.5)
    fig.suptitle('RQ1. Do article bodies state stronger or weaker than abstracts? (right of 0 = more in bodies)', x=0.01, ha='left', fontsize=13, fontweight='bold')
    fig.tight_layout()
    fig.savefig(OUT / 'en_rq1_sensitivity.png')
    plt.close(fig)


def rq3(res):
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2))
    for ax, (name, title) in zip(axes, (('full_text', 'Full text'), ('topic_words_removed', 'Adverse-event words removed'))):
        r = res['main']['rq3'][name]
        m = np.array(r['table'])
        ax.imshow(m, cmap=SEQ, vmin=0, vmax=max(1, m.max()), aspect='auto')
        for i in range(m.shape[0]):
            for j in range(m.shape[1]):
                ax.text(j, i, str(m[i, j]), ha='center', va='center', fontsize=9.5, color='white' if m[i, j] >= 0.55 * m.max() else INK)
        short = {'GI': 'GI', 'NAION': 'NAION', 'SUICIDALITY': 'Suicid.', 'PANCREATITIS': 'Pancr.', 'GASTROPARESIS': 'Gastrop.'}
        ax.set_xticks(range(len(r['bundle_columns'])), ['+'.join(short.get(x, x) for x in b.split('+')) for b in r['bundle_columns']], fontsize=8.5, rotation=30, ha='right')
        ax.set_xlabel('bundle (GI = gastroparesis + pancreatitis)', fontsize=8.5)
        ax.set_yticks(range(m.shape[0]), [f"Cluster {c['cluster'] + 1}: " + ', '.join(c['top_terms'][:3]) for c in r['clusters']], fontsize=8.5)
        ax.tick_params(length=0)
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.set_title(f"{title}: k={r['k']}, silhouette {max(r['silhouette_by_k'].values()):.2f}, Cramer's V {r['cramers_v_cluster_x_bundle']}", loc='left', fontsize=10)
    fig.suptitle('RQ3. Article clusters x adverse-event bundle (merged bundles)', x=0.01, ha='left', fontsize=13, fontweight='bold')
    fig.tight_layout()
    fig.savefig(OUT / 'en_rq3_clusters.png')
    plt.close(fig)


def main(field='conditions'):
    res = json.loads((OUT / 'rq_en_results.json').read_text(encoding='utf-8'))
    f = OUT / 'roundtrip_results.json'
    rt = json.loads(f.read_text(encoding='utf-8')) if f.exists() else None
    rq1(res)
    rq2(res, res.get('main_condition_lexicon', field))
    preservation(res, rt)
    sensitivity(res)
    rq3(res)
    print('figures written to', OUT)


if __name__ == '__main__':
    main()
