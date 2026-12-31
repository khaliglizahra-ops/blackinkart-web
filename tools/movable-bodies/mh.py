"""MakeHuman (CC0) dosyalarını okuyan yardımcılar: taban mesh, hedefler, iskelet."""
import json
import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, '..', 'body-source')
ASSETS = os.environ.get('MH_ASSETS', os.path.expanduser('~/Downloads/Claude/makehuman-assets'))


def read_obj(path, group=None):
    """-> verts, uvs, yüz köşeleri [(v, vt), ...] listesi (0 tabanlı)."""
    v, vt, f, g = [], [], [], None
    for l in open(path):
        p = l.split()
        if not p:
            continue
        if p[0] == 'v':
            v.append([float(x) for x in p[1:4]])
        elif p[0] == 'vt':
            vt.append([float(x) for x in p[1:3]])
        elif p[0] == 'g':
            g = ' '.join(p[1:])
        elif p[0] == 'f' and (group is None or g == group):
            f.append([tuple(int(t) - 1 if t else -1 for t in c.split('/')[:2]) for c in p[1:]])
    return np.array(v), np.array(vt), f


def target(name, n):
    d = np.zeros((n, 3))
    for l in open(os.path.join(SRC, name)):
        if l[0] == '#' or not l.strip():
            continue
        p = l.split()
        d[int(p[0])] += [float(x) for x in p[1:4]]
    return d


KEEP = ['root', 'spine05', 'spine04', 'spine03', 'spine02', 'spine01', 'neck01', 'neck02', 'neck03', 'head']
for s in 'LR':
    KEEP += [f'{b}.{s}' for b in ('clavicle', 'shoulder01', 'upperarm01', 'upperarm02', 'lowerarm01', 'lowerarm02', 'wrist')]
    KEEP += [f'finger{i}-{j}.{s}' for i in range(1, 6) for j in range(1, 4)]
    KEEP += [f'{b}.{s}' for b in ('pelvis', 'upperleg01', 'upperleg02', 'lowerleg01', 'lowerleg02', 'foot')]


def skeleton(P):
    d = json.load(open(os.path.join(ASSETS, 'rig/default.mhskel')))
    bones, joints = d['bones'], d['joints']
    pos = lambda j: P[joints[j]].mean(0)

    def up(b):
        while b not in KEEP:
            b = bones[b]['parent']
        return b
    parent = [KEEP.index(up(bones[b]['parent'])) if bones[b]['parent'] else -1 for b in KEEP]
    head = np.array([pos(bones[b]['head']) for b in KEEP])
    tail = np.array([pos(bones[b]['tail']) for b in KEEP])
    W = np.zeros((len(P), len(KEEP)))
    for b, vw in json.load(open(os.path.join(ASSETS, 'rig/default_weights.mhw')))['weights'].items():
        k = KEEP.index(up(b))
        for i, w in vw:
            W[i, k] += w
    s = W.sum(1, keepdims=True)
    W = np.divide(W, s, out=np.zeros_like(W), where=s > 0)
    return parent, head, tail, W
