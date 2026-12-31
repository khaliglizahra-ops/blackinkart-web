/**
 * Dövmeyi derinin üstüne "şablon gibi" serer.
 *
 * Eski yöntem (DecalGeometry) tasarımı düz bir projektör gibi yansıtıyordu: kolun
 * yanlarında esniyor ve model kımıldayınca yerinde kalıyordu. Burada tıklanan noktadan
 * başlayıp yüzey boyunca yürüyerek her köşeye bir (u, v) veriliyor (ayrık üstel harita,
 * Schmidt vd. 2006). Koordinatlar köşelere yazıldığı için dövme kolla birlikte bükülür.
 */
import * as THREE from 'three';

export interface Hit {
  /** Dinlenme pozundaki nokta, normal ve ekranda "yukarı"ya karşılık gelen teğet. */
  point: THREE.Vector3;
  normal: THREE.Vector3;
  up: THREE.Vector3;
  tri: number;
  /** Pozlanmış nokta (model uzayı). */
  posed: THREE.Vector3;
}

interface Topo {
  weld: Uint32Array;
  pos: Float32Array;
  nor: Float32Array;
  adjStart: Uint32Array;
  adj: Uint32Array;
}
const topoCache = new WeakMap<THREE.BufferGeometry, Topo>();

function topology(geo: THREE.BufferGeometry): Topo {
  const hit = topoCache.get(geo);
  if (hit) return hit;
  const p = geo.attributes.position;
  const n = geo.attributes.normal;
  const map = new Map<string, number>();
  const weld = new Uint32Array(p.count);
  const pos: number[] = [];
  const nor: number[] = [];
  for (let i = 0; i < p.count; i++) {
    const k = `${p.getX(i).toFixed(4)},${p.getY(i).toFixed(4)},${p.getZ(i).toFixed(4)}`;
    let j = map.get(k);
    if (j === undefined) {
      j = pos.length / 3;
      map.set(k, j);
      pos.push(p.getX(i), p.getY(i), p.getZ(i));
      nor.push(n.getX(i), n.getY(i), n.getZ(i));
    }
    weld[i] = j;
  }
  const sets: Set<number>[] = Array.from({ length: pos.length / 3 }, () => new Set());
  const ix = geo.index!.array;
  for (let t = 0; t < ix.length; t += 3) {
    const a = weld[ix[t]], b = weld[ix[t + 1]], c = weld[ix[t + 2]];
    sets[a].add(b).add(c);
    sets[b].add(a).add(c);
    sets[c].add(a).add(b);
  }
  const adjStart = new Uint32Array(sets.length + 1);
  const adj: number[] = [];
  sets.forEach((s, i) => {
    adjStart[i] = adj.length;
    s.forEach((v) => v !== i && adj.push(v));
  });
  adjStart[sets.length] = adj.length;
  const topo = { weld, pos: new Float32Array(pos), nor: new Float32Array(nor), adjStart, adj: new Uint32Array(adj) };
  topoCache.set(geo, topo);
  return topo;
}

/** Tasarımı w × h (dm) boyutunda, `deg` derece döndürerek yüzeye yazar. */
export function layTattoo(skin: THREE.SkinnedMesh, hit: Hit, w: number, h: number, deg: number) {
  const geo = skin.geometry;
  const { weld, pos, nor, adjStart, adj } = topology(geo);
  const attr = geo.attributes.aTattoo as THREE.BufferAttribute;
  const count = pos.length / 3;
  const reach = Math.hypot(w, h) * 0.5 + 0.6;

  const V = (a: Float32Array, i: number, o = new THREE.Vector3()) => o.fromArray(a, i * 3);
  const dist = new Float32Array(count).fill(Infinity);
  const U = new Float32Array(count);
  const W = new Float32Array(count);
  const tan = new Float32Array(count * 3); // taşınan "sağ" yönü
  const done = new Uint8Array(count);

  const n0 = hit.normal;
  const up0 = hit.up.clone().addScaledVector(n0, -hit.up.dot(n0)).normalize();
  const right0 = new THREE.Vector3().crossVectors(up0, n0).normalize();

  const q = new THREE.Quaternion();
  const d = new THREE.Vector3(), t = new THREE.Vector3(), b = new THREE.Vector3(), nv = new THREE.Vector3(), nq = new THREE.Vector3();
  const pv = new THREE.Vector3(), pq = new THREE.Vector3();

  /** v noktasını (n, t) çerçevesinde düzleme açar; uzunluk korunur. */
  function unfold(from: THREE.Vector3, to: THREE.Vector3, n: THREE.Vector3, right: THREE.Vector3): [number, number] {
    d.subVectors(to, from);
    const len = d.length();
    b.crossVectors(n, right);
    const x = d.dot(right), y = d.dot(b);
    const l = Math.hypot(x, y) || 1e-9;
    return [(x / l) * len, (y / l) * len];
  }

  // ikili yığın
  const heap: number[] = [];
  const key: number[] = [];
  const push = (v: number, k: number) => {
    let i = heap.length;
    heap.push(v); key.push(k);
    while (i) {
      const p = (i - 1) >> 1;
      if (key[p] <= key[i]) break;
      [heap[p], heap[i]] = [heap[i], heap[p]]; [key[p], key[i]] = [key[i], key[p]];
      i = p;
    }
  };
  const pop = () => {
    const v = heap[0], lv = heap.pop()!, lk = key.pop()!;
    if (heap.length) {
      heap[0] = lv; key[0] = lk;
      for (let i = 0; ;) {
        let s = i;
        for (const c of [2 * i + 1, 2 * i + 2]) if (c < heap.length && key[c] < key[s]) s = c;
        if (s === i) break;
        [heap[s], heap[i]] = [heap[i], heap[s]]; [key[s], key[i]] = [key[i], key[s]];
        i = s;
      }
    }
    return v;
  };

  const seeds = new Set<number>();
  const ix = geo.index!.array;
  for (let k = 0; k < 3; k++) {
    const a = weld[ix[hit.tri * 3 + k]];
    seeds.add(a);
    for (let e = adjStart[a]; e < adjStart[a + 1]; e++) seeds.add(adj[e]);
  }
  for (const s of seeds) {
    V(pos, s, pv); V(nor, s, nv);
    if (nv.dot(n0) < 0.2) continue;
    [U[s], W[s]] = unfold(hit.point, pv, n0, right0);
    t.copy(right0).applyQuaternion(q.setFromUnitVectors(n0, nv)).toArray(tan, s * 3);
    dist[s] = pv.distanceTo(hit.point);
    push(s, dist[s]);
  }

  while (heap.length) {
    const v = pop();
    if (done[v]) continue;
    V(pos, v, pv); V(nor, v, nv);
    if (!seeds.has(v)) {
      // yerleşmiş komşuların tahminlerinin ortalaması: tek yolun zikzağını siler
      let su = 0, sw = 0, k = 0;
      const st = new THREE.Vector3();
      for (let e = adjStart[v]; e < adjStart[v + 1]; e++) {
        const o = adj[e];
        if (!done[o]) continue;
        V(pos, o, pq); V(nor, o, nq); V(tan, o, t);
        const [x, y] = unfold(pq, pv, nq, t);
        // karşı taraftan dolanıp gelen dal ortalamaya karışmasın
        if (Math.abs(Math.hypot(U[o] + x, W[o] + y) - dist[v]) > 0.35 + dist[v] * 0.5) continue;
        const g = 1 / (pq.distanceTo(pv) + 1e-4);
        su += (U[o] + x) * g; sw += (W[o] + y) * g; k += g;
        st.addScaledVector(t.applyQuaternion(q.setFromUnitVectors(nq, nv)), g);
      }
      if (!k) continue;
      U[v] = su / k; W[v] = sw / k;
      st.addScaledVector(nv, -st.dot(nv)).normalize().toArray(tan, v * 3);
    }
    done[v] = 1;
    if (dist[v] > reach) continue;
    for (let e = adjStart[v]; e < adjStart[v + 1]; e++) {
      const o = adj[e];
      if (done[o]) continue;
      const nd = dist[v] + V(pos, o, pq).distanceTo(pv);
      if (nd < dist[o]) { dist[o] = nd; push(o, nd); }
    }
  }

  const r = THREE.MathUtils.degToRad(deg);
  const c = Math.cos(r), s = Math.sin(r);
  for (let i = 0; i < weld.length; i++) {
    const v = weld[i];
    if (!done[v]) { attr.setXYZ(i, 9, 9, 0); continue; }
    const x = U[v] * c + W[v] * s, y = -U[v] * s + W[v] * c;
    attr.setXYZ(i, x / w + 0.5, y / h + 0.5, 1);
  }
  attr.needsUpdate = true;
}

/** Pozlanmış gövdeye ışın atar (ray model uzayında). */
export function pickSkin(skin: THREE.SkinnedMesh, ray: THREE.Ray, camUp: THREE.Vector3): Hit | null {
  const geo = skin.geometry;
  const p = geo.attributes.position, ix = geo.index!.array;
  const posed = new Float32Array(p.count * 3);
  const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    skin.applyBoneTransform(i, v.fromBufferAttribute(p, i));
    v.toArray(posed, i * 3);
  }
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), h = new THREE.Vector3();
  let best = Infinity, tri = -1;
  const at = new THREE.Vector3();
  for (let t = 0; t < ix.length; t += 3) {
    a.fromArray(posed, ix[t] * 3); b.fromArray(posed, ix[t + 1] * 3); c.fromArray(posed, ix[t + 2] * 3);
    if (!ray.intersectTriangle(a, b, c, true, h)) continue;
    const d = h.distanceToSquared(ray.origin);
    if (d < best) { best = d; tri = t / 3; at.copy(h); }
  }
  if (tri < 0) return null;
  const [i, j, k] = [ix[tri * 3], ix[tri * 3 + 1], ix[tri * 3 + 2]];
  a.fromArray(posed, i * 3); b.fromArray(posed, j * 3); c.fromArray(posed, k * 3);
  const bc = THREE.Triangle.getBarycoord(at, a, b, c, new THREE.Vector3())!;
  const mix = (attr: THREE.BufferAttribute | THREE.InterleavedBufferAttribute) => {
    const o = new THREE.Vector3();
    o.addScaledVector(v.fromBufferAttribute(attr, i), bc.x);
    o.addScaledVector(v.fromBufferAttribute(attr, j), bc.y);
    return o.addScaledVector(v.fromBufferAttribute(attr, k), bc.z);
  };
  const point = mix(p);
  const normal = mix(geo.attributes.normal).normalize();
  // ekrandaki "yukarı"yı pozlanmış üçgenden dinlenme pozundaki üçgene geri taşı
  const e1 = b.clone().sub(a), e2 = c.clone().sub(a);
  const pn = new THREE.Vector3().crossVectors(e1, e2).normalize();
  const u = camUp.clone().addScaledVector(pn, -camUp.dot(pn));
  const d11 = e1.dot(e1), d12 = e1.dot(e2), d22 = e2.dot(e2), u1 = u.dot(e1), u2 = u.dot(e2);
  const det = d11 * d22 - d12 * d12 || 1e-12;
  const A = new THREE.Vector3().fromBufferAttribute(p, i);
  const up = new THREE.Vector3()
    .addScaledVector(v.fromBufferAttribute(p, j).sub(A), (u1 * d22 - u2 * d12) / det)
    .addScaledVector(v.fromBufferAttribute(p, k).sub(A), (u2 * d11 - u1 * d12) / det);
  if (up.lengthSq() < 1e-8) up.set(0, 1, 0);
  return { point, normal, up: up.normalize(), tri, posed: at.clone() };
}
