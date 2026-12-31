"""İskeletli, hareket edebilen kadın/erkek mankenleri üretir -> public/models/body-{female,male}.glb

    python3 tools/movable-bodies/build.py            # MH_ASSETS=... iskelet dosyalarının klasörü

Biçim ve iskelet: MakeHuman (CC0), atletik beden hedefleri (body-source/t_*.target). Hüseyin'in kararı (31 Aralık 2026): gerçek insan değil HEYKEL gibi
görünsün; anatomi (kas, kemik, bel, kalça) korunur, yalnızca mahrem ayrıntı silinir. Bkz. soften().
Birim: 1 = 10 cm. Kemiklerin dinlenme dönüşü sıfırdır (yalnızca öteleme); böylece pozlar
tarayıcıda doğrudan dünya eksenlerinde yazılabilir.
"""
import json
import struct
import sys
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.sparse import coo_matrix
from mh import *

OUT = os.path.join(HERE, '..', '..', 'public', 'models')
RNG = np.random.default_rng(7)

# MakeHuman'in heykeltıraş elinden çıkma atletik biçimleri (CC0). Formülle kas eklemekten vazgeçildi.
SEX = {
    'male': {'t_base_m.target': 1, 't_male.target': .85, 't_prop_m.target': .85},
    # üst beden bilerek yumuşak: ilk atletik hali erkek gibi durdu (31 Aralık 2026, Hüseyin'in isteği)
    'female': {
        't_base_f.target': 1, 't_female.target': .2, 't_prop_f.target': .85, 't_chest_full.target': .3,
        't_f_shoulder.target': .55, 't_f_vshape.target': .3, 't_f_waist.target': .35, 't_f_neck.target': .6,
        't_f_dorsi.target': .6, 't_f_pec.target': .4, 't_f_upperarm-muscle.target': .6,
        't_f_upperarm-scale-depth.target': .5, 't_f_upperarm-shoulder-muscle.target': .7, 't_f_lowerarm-muscle.target': .5,
    },
}
HEIGHT, FLOOR = 16.7, -8.17


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------ mesh yardımcıları
def tri(faces):
    out = []
    for f in faces:
        for k in range(1, len(f) - 1):
            out.append((f[0], f[k], f[k + 1]))
    return out


def normals(P, T):
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    n = np.cross(b - a, c - a)
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, T[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


def subdivide(P, A, UV, F, FU, sel):
    """Seçili yüzlerde Catmull-Clark; sınırdaki yüzler çatlak kalmasın diye yelpaze üçgenlenir.
    A: köşe başına doğrusal ara değerlenen nitelikler (ağırlık, AO, kumaş mesafesi)."""
    nv, nu = len(P), len(UV)
    ef = {}
    for fi, f in enumerate(F):
        for k in range(len(f)):
            ef.setdefault(tuple(sorted((f[k], f[(k + 1) % len(f)]))), []).append(fi)
    fp = {fi: P[F[fi]].mean(0) for fi in range(len(F))}
    split = {e for fi in np.nonzero(sel)[0] for e in
             [tuple(sorted((F[fi][k], F[fi][(k + 1) % len(F[fi])]))) for k in range(len(F[fi]))]}
    newP, newA, newU = [], [], []
    ev, eu = {}, {}
    for e in split:
        fs = ef[e]
        mid = (P[e[0]] + P[e[1]]) / 2
        inner = len(fs) == 2 and sel[fs[0]] and sel[fs[1]]
        ev[e] = nv + len(newP)
        newP.append((P[e[0]] + P[e[1]] + fp[fs[0]] + fp[fs[1]]) / 4 if inner else mid)
        newA.append((A[e[0]] + A[e[1]]) / 2)
    vf = [[] for _ in range(nv)]
    for fi, f in enumerate(F):
        for v in f:
            vf[v].append(fi)
    ve = [[] for _ in range(nv)]
    for e in ef:
        ve[e[0]].append(e); ve[e[1]].append(e)
    P2 = P.copy()
    for v in range(nv):
        if vf[v] and all(sel[i] for i in vf[v]) and all(len(ef[e]) == 2 for e in ve[v]):
            n = len(vf[v])
            Q = np.mean([fp[i] for i in vf[v]], 0)
            R = np.mean([(P[e[0]] + P[e[1]]) / 2 for e in ve[v]], 0)
            P2[v] = (Q + 2 * R + (n - 3) * P[v]) / n

    def umid(a, b):
        k = (min(a, b), max(a, b))
        if k not in eu:
            eu[k] = nu + len(newU)
            newU.append((UV[a] + UV[b]) / 2)
        return eu[k]
    T, TU = [], []
    for fi, f in enumerate(F):
        fu, m = FU[fi], len(f)
        ring, ringu = [], []
        for k in range(m):
            e = tuple(sorted((f[k], f[(k + 1) % m])))
            ring.append(f[k]); ringu.append(fu[k])
            if e in split:
                ring.append(ev[e]); ringu.append(umid(fu[k], fu[(k + 1) % m]))
        if sel[fi]:
            c = nv + len(newP); newP.append(fp[fi]); newA.append(A[f].mean(0))
            cu = nu + len(newU); newU.append(UV[fu].mean(0))
            for k in range(m):
                a, b, z = ring[2 * k], ring[2 * k + 1], ring[2 * k - 1]
                au, bu, zu = ringu[2 * k], ringu[2 * k + 1], ringu[2 * k - 1]
                T += [(a, b, c), (a, c, z)]; TU += [(au, bu, cu), (au, cu, zu)]
        elif len(ring) == m:
            T += tri([ring]); TU += tri([ringu])
        else:
            c = nv + len(newP); newP.append(fp[fi]); newA.append(A[f].mean(0))
            cu = nu + len(newU); newU.append(UV[fu].mean(0))
            for k in range(len(ring)):
                T.append((ring[k], ring[(k + 1) % len(ring)], c))
                TU.append((ringu[k], ringu[(k + 1) % len(ring)], cu))
    return (np.vstack([P2, newP]), np.vstack([A, newA]), np.vstack([UV, newU]), np.array(T), np.array(TU))


def adjacency(n, T):
    i = np.concatenate([T[:, 0], T[:, 1], T[:, 2]]); j = np.concatenate([T[:, 1], T[:, 2], T[:, 0]])
    M = coo_matrix((np.ones(2 * len(i)), (np.r_[i, j], np.r_[j, i])), shape=(n, n)).tocsr()
    M.data[:] = 1
    d = np.asarray(M.sum(1)).ravel()
    return M, np.maximum(d, 1)[:, None]


def point_ao(P, N, T):
    """Disk yaklaşımıyla köşe başına ortam kapanması (kendi üzerine)."""
    area = np.zeros(len(P))
    a = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1) / 6
    for k in range(3):
        np.add.at(area, T[:, k], a)
    occ = np.zeros(len(P))
    for s in range(0, len(P), 400):
        d = P[None] - P[s:s + 400, None]
        r2 = (d ** 2).sum(-1) + 1e-6
        r = np.sqrt(r2)
        ci = np.clip((d * N[s:s + 400, None]).sum(-1) / r, 0, 1)
        cj = np.clip(-(d * N[None]).sum(-1) / r, 0, 1)
        k = area[None] * ci * cj / (np.pi * r2 + area[None]) * np.exp(-r / 2.2)
        k[r < .06] = 0
        occ[s:s + 400] = k.sum(1)
    return np.clip(1 - occ * .95, .5, 1)  # taban: poz değişince koltukaltında leke kalmasın


def eyelids(P):
    """Klasik heykel bakışı: yarı inik göz kapakları."""
    P = P.copy()
    raw = json.load(open(os.path.join(ASSETS, 'rig/default_weights.mhw')))['weights']
    J = json.load(open(os.path.join(ASSETS, 'rig/default.mhskel')))['joints']
    for side in 'LR':
        c = P[J[f'eye.{side}____head']].mean(0)
        for bone, deg in (('orbicularis03', 9), ('orbicularis04', -4)):
            w = np.zeros(len(P))
            for v, k in raw[f'{bone}.{side}']: w[v] = k
            t = np.radians(deg) * w
            y, z = P[:, 1] - c[1], P[:, 2] - c[2]
            P[:, 1], P[:, 2] = c[1] + y * np.cos(t) - z * np.sin(t), c[2] + y * np.sin(t) + z * np.cos(t)
    return P


def soften(B, T, tips, crotch):
    """YALNIZCA göğüs ucu ve kasıktaki ayrıntıyı siler. Kas, kemik, göğüs, bel ve kalça biçimine
    dokunma: tüm gövdeyi yumuşatmak formu yok etti (31 Aralık 2026, Hüseyin'in itirazı)."""
    B = B.copy()
    M, deg = adjacency(len(B), T)
    k, wide = np.zeros(len(B)), np.zeros(len(B))
    for c in tips:
        zone = np.nonzero((np.linalg.norm(B - c, axis=1) < .6) & (B[:, 2] > .3))[0]
        d = np.linalg.norm(B[zone][:, None] - B[zone][None], axis=2)
        ring = np.where((d > .14) & (d < .32), 1., 0.)
        out = B[zone, 2] - (ring @ B[zone, 2]) / np.maximum(ring.sum(1), 1)
        c = B[zone[np.argmax(np.where(ring.sum(1) > 3, out, -9))]]
        print('  uç', c.round(2))
        dist = np.linalg.norm(B - c, axis=1)
        k = np.maximum(k, 1 - sstep(.2, .46, dist)); wide = np.maximum(wide, 1 - sstep(.35, .8, dist))
    groin = 1 - sstep(.3, .7, np.linalg.norm((B - crotch) / [.8, 1, 1.5], axis=1))
    for _ in range(110): B += (M @ B / deg - B) * .5 * k[:, None]
    for _ in range(7): B += (M @ B / deg - B) * .5 * wide[:, None]
    for _ in range(30):  # Taubin: düzleştirir ama hacmi küçültmez, uyluk arası oyulmaz
        B += (M @ B / deg - B) * .5 * groin[:, None]
        B -= (M @ B / deg - B) * .52 * groin[:, None]
    return B


def pore_tile(size=512, cells=2600):
    """İnce ölçek: döşenebilir gözenek/çizgi dokusu. RG = normal, B = pürüzlülük lekesi."""
    from scipy.spatial import cKDTree
    p = RNG.random((cells, 2)) * size
    t = cKDTree(p, boxsize=size)
    g = np.stack(np.meshgrid(np.arange(size), np.arange(size)), -1).reshape(-1, 2) + .0
    d, _ = t.query(g, k=2)
    edge = (d[:, 1] - d[:, 0]).reshape(size, size)
    h = np.clip(edge / 4.5, 0, 1) ** .6
    pores = np.exp(-(cKDTree(RNG.random((420, 2)) * size, boxsize=size).query(g)[0].reshape(size, size) / 2.0) ** 2)
    h = h * .55 - pores * .9
    h = ndimage.gaussian_filter(h, .8, mode='wrap')
    gx = ndimage.sobel(h, 1, mode='wrap'); gy = ndimage.sobel(h, 0, mode='wrap')
    n = np.dstack([-gx * .55, gy * .55, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2, keepdims=True)
    blot = ndimage.gaussian_filter(RNG.random((size, size)), 22, mode='wrap')
    blot = (blot - blot.min()) / np.ptp(blot)
    rough = np.clip(.5 + (blot - .5) * .7 - pores * .25 + (h - h.mean()) * .15, 0, 1)
    return Image.fromarray((np.dstack([n[..., 0] * .5 + .5, n[..., 1] * .5 + .5, rough]) * 255).astype('uint8'))


# ------------------------------------------------------------------ GLB yazıcı
class GLB:
    def __init__(s):
        s.bin = bytearray(); s.j = dict(asset=dict(version='2.0', generator='blackinkart movable-bodies'),
            extensionsUsed=[], bufferViews=[], accessors=[], meshes=[], nodes=[], materials=[],
            skins=[])

    def view(s, data, target=None):
        while len(s.bin) % 4: s.bin.append(0)
        v = dict(buffer=0, byteOffset=len(s.bin), byteLength=len(data))
        if target: v['target'] = target
        s.bin += data; s.j['bufferViews'].append(v); return len(s.j['bufferViews']) - 1

    def acc(s, a, typ, norm=False, target=34962, mm=False):
        ct = {'float32': 5126, 'uint8': 5121, 'int8': 5120, 'uint16': 5123, 'uint32': 5125}[a.dtype.name]
        d = dict(bufferView=s.view(a.tobytes(), target), componentType=ct, count=len(a), type=typ)
        if norm: d['normalized'] = True
        if mm: d['min'] = a.min(0).tolist(); d['max'] = a.max(0).tolist()
        s.j['accessors'].append(d); return len(s.j['accessors']) - 1

    def mesh(s, name, P, N, uv, W, T, mat, extra=None):
        """extra: köşe başına 2 kanal (AO, boş) -> TEXCOORD_1"""
        o = np.argsort(-W, 1)[:, :4]
        w = np.take_along_axis(W, o, 1); w /= w.sum(1, keepdims=True)
        w8 = np.round(w * 255).astype(int); w8[:, 0] += 255 - w8.sum(1)
        n8 = np.zeros((len(N), 4), 'int8'); n8[:, :3] = np.round(N * 127)
        at = dict(POSITION=s.acc(P.astype('float32'), 'VEC3', mm=True), NORMAL=s.acc_n(n8),
                  TEXCOORD_0=s.acc(uv.astype('float32'), 'VEC2'),
                  JOINTS_0=s.acc(np.where(w8 > 0, o, 0).astype('uint8'), 'VEC4'), WEIGHTS_0=s.acc(w8.astype('uint8'), 'VEC4', True))
        if extra is not None: at['TEXCOORD_1'] = s.acc(extra.astype('float32'), 'VEC2')
        T = T.astype('uint32' if len(P) > 65535 else 'uint16')
        ix = s.acc(T.reshape(-1), 'SCALAR', target=34963)
        s.j['meshes'].append(dict(name=name, primitives=[dict(attributes=at, indices=ix, material=mat)]))
        s.j['nodes'].append(dict(name=name, mesh=len(s.j['meshes']) - 1, skin=0))
        print(f'  {name}: {len(P)} köşe, {len(T)} üçgen')

    def acc_n(s, n8):
        i = s.view(n8.tobytes(), 34962); s.j['bufferViews'][i]['byteStride'] = 4
        s.j['accessors'].append(dict(bufferView=i, componentType=5120, normalized=True, count=len(n8), type='VEC3'))
        if 'KHR_mesh_quantization' not in s.j['extensionsUsed']:
            s.j['extensionsUsed'].append('KHR_mesh_quantization'); s.j['extensionsRequired'] = ['KHR_mesh_quantization']
        return len(s.j['accessors']) - 1

    def save(s, path):
        while len(s.bin) % 4: s.bin.append(0)
        s.j['buffers'] = [dict(byteLength=len(s.bin))]
        j = json.dumps(s.j, separators=(',', ':')).encode(); j += b' ' * (-len(j) % 4)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 28 + len(j) + len(s.bin)))
            f.write(struct.pack('<II', len(j), 0x4E4F534A) + j + struct.pack('<II', len(s.bin), 0x004E4942) + bytes(s.bin))
        print(' ', path, f'{os.path.getsize(path) / 1e6:.2f} MB')


def split_seams(T, TU, uv):
    """(köşe, uv) çiftlerini tek indekse indirger -> köşe seçimi, uv, üçgenler."""
    key = T.reshape(-1).astype(np.int64) * (len(uv) + 1) + TU.reshape(-1)
    u, first, inv = np.unique(key, return_index=True, return_inverse=True)
    return T.reshape(-1)[first], uv[TU.reshape(-1)[first]] * [1, -1] + [0, 1], inv.reshape(-1, 3)


# ------------------------------------------------------------------ derleme
def build(sex):
    print(sex)
    V, VT, F = read_obj(os.path.join(SRC, 'mh_base.obj'), 'body')
    # kas hedefi kadın yüzünü sertleştiriyor: yüze uygulanmaz
    face = skeleton(V)[3][:, KEEP.index('head')][:, None] if sex == 'female' else 0
    P = V + sum(target(t, len(V)) * k * (1 - face if t == 't_female.target' else 1) for t, k in SEX[sex].items())
    nb = 1 + max(c[0] for f in F for c in f)
    k = HEIGHT / np.ptp(P[:nb, 1])
    P = P * k + [0, FLOOR - P[:nb, 1].min() * k, 0]
    P = eyelids(P)
    parent, head, _, W = skeleton(P)
    Fv = [[c[0] for c in f] for f in F]; Fu = [[c[1] for c in f] for f in F]
    B, WB = P[:nb].copy(), W[:nb]
    T0 = np.array(tri(Fv))
    d = json.load(open(os.path.join(ASSETS, 'rig/default.mhskel')))
    tips = [P[d['joints'][d['bones'][f'breast.{x}']['tail']]].mean(0) for x in 'LR']
    mid = B[(np.abs(B[:, 0]) < .12) & (B[:, 1] > -3) & (B[:, 1] < 2)]
    crotch = np.array([0, mid[:, 1].min() + .1, .2]); print('  kasık', crotch.round(2), 'göğüs', np.round(tips, 2).tolist())
    B = soften(B, T0, tips, crotch)
    ao = point_ao(B, normals(B, T0), T0)
    near = 1 - sstep(.7, 1.5, np.linalg.norm(B - crotch, axis=1))
    ao = ao + (1 - ao) * near * .8  # bacak arası koyu leke gibi durmasın
    headw = WB[:, [KEEP.index(b) for b in ('head',)]].sum(1)
    fine = WB[:, [i for i, b in enumerate(KEEP) if b.startswith('finger') or b.startswith('foot')]].sum(1)
    sel = np.array([headw[f].max() < .5 and fine[f].max() < .6 for f in Fv])
    A = np.hstack([WB, ao[:, None]])
    P2, A2, U2, T2, TU2 = subdivide(B, A, VT, Fv, Fu, sel)
    N2 = normals(P2, T2)
    W2, ao2 = A2[:, :-1], A2[:, -1]
    g = GLB()
    for i, b in enumerate(KEEP):
        g.j['nodes'].append(dict(name=b, translation=(head[i] - (head[parent[i]] if parent[i] >= 0 else 0)).tolist()))
    for i, p in enumerate(parent):
        if p >= 0: g.j['nodes'][p].setdefault('children', []).append(i)
    ibm = np.tile(np.eye(4, dtype='float32'), (len(KEEP), 1, 1)); ibm[:, 3, :3] = -head
    g.j['skins'].append(dict(joints=list(range(len(KEEP))), skeleton=0, inverseBindMatrices=g.acc(ibm.reshape(-1, 16), 'MAT4', target=None)))
    g.j['materials'].append(dict(name='skin', pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=.6)))
    vi, uv, T = split_seams(T2, TU2, U2)
    g.mesh('body', P2[vi], N2[vi], uv, W2[vi], T, 0, np.stack([ao2[vi], np.zeros(len(vi))], 1))
    # heykel gözü: boş göz çukuru yerine taş göz küresi
    for grp in ('helper-l-eye', 'helper-r-eye'):
        _, evt, ef = read_obj(os.path.join(SRC, 'mh_base.obj'), grp)
        t = np.array([[c[0] for c in x] for x in tri(ef)]); used = np.unique(t); re = np.full(len(P), -1); re[used] = np.arange(len(used))
        w = np.zeros((len(used), len(KEEP))); w[:, KEEP.index('head')] = 1
        X, tt = P[used], re[t]
        g.mesh('eye-' + grp[7], X, normals(X, tt), np.zeros((len(X), 2)), w, tt, 0, np.stack([np.full(len(X), .8), np.zeros(len(X))], 1))
    g.j['scenes'] = [dict(nodes=[0] + list(range(len(KEEP), len(g.j['nodes']))))]; g.j['scene'] = 0
    g.save(os.path.join(OUT, f'body-{sex}.glb'))


if __name__ == '__main__':
    pore_tile().save(os.path.join(OUT, 'skin-detail.webp'), quality=88, method=6)
    for s in (sys.argv[1:] or SEX):
        build(s)
