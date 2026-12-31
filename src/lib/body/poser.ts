/**
 * Gövdeyi hareket ettirir: hazır pozlar, sürüklenebilir eklemler, hafif nefes.
 *
 * Eller ve ayaklar hedef noktalarla, dirsek ve dizler yön noktalarıyla tanımlı; iki
 * kemikli ters kinematik dirseğin/dizin yalnızca doğal yönde bükülmesini sağlar.
 * Tüm konumlar model uzayında (1 = 10 cm; zemin y ≈ -8.2).
 */
import * as THREE from 'three';
import type { Body } from './model';

type V3 = [number, number, number];
interface ArmPose { hand: V3; elbow: V3; twist?: number; bend?: number; curl?: number }
interface LegPose { foot: V3; knee: V3; yaw?: number; lift?: number }
export interface Pose { hips?: V3; chest?: V3; head?: V3; L: ArmPose; R: ArmPose; legL: LegPose; legR: LegPose }

const STAND_L: LegPose = { foot: [1.15, -7.46, -0.1], knee: [1.5, -3.5, 4], yaw: 8 };
const STAND_R: LegPose = { foot: [-1.35, -7.46, 0.15], knee: [-1.9, -3.5, 4], yaw: -14 };
const RELAX_L: ArmPose = { hand: [2.9, 0.92, 0.55], elbow: [4, 2.6, -3], twist: -65, curl: 24 };
const RELAX_R: ArmPose = { hand: [-2.9, 0.92, 0.55], elbow: [-4, 2.6, -3], twist: -65, curl: 24 };

export const POSES: Record<string, Pose> = {
  dogal: { hips: [0, 0, -2], chest: [0, 3, 1], head: [2, 8, 0], L: RELAX_L, R: RELAX_R, legL: STAND_L, legR: STAND_R },
  acik: {
    L: { hand: [6.1, 4.0, 0.7], elbow: [4, 2.5, -4], twist: -60, curl: 12 },
    R: { hand: [-6.1, 4.0, 0.7], elbow: [-4, 2.5, -4], twist: -60, curl: 12 },
    legL: { foot: [1.7, -7.46, 0], knee: [2, -3.5, 4], yaw: 12 },
    legR: { foot: [-1.7, -7.46, 0], knee: [-2, -3.5, 4], yaw: -12 },
  },
  onkol: {
    chest: [0, -6, 0], head: [10, 14, 0],
    L: { hand: [2.0, 3.05, 4.0], elbow: [4, 0, 0], twist: -120, curl: 14 },
    R: RELAX_R, legL: STAND_L, legR: STAND_R,
  },
  bel: {
    hips: [0, 0, 3], chest: [0, 0, -2], head: [0, -6, 0],
    L: { hand: [1.95, 1.5, 0.55], elbow: [6, 2.6, -1.2], twist: -35, bend: -40, curl: 34 },
    R: { hand: [-1.95, 1.5, 0.55], elbow: [-6, 2.6, -1.2], twist: -35, bend: -40, curl: 34 },
    legL: { foot: [1.75, -7.46, 0.3], knee: [2.2, -3.5, 4], yaw: 20 }, legR: STAND_R,
  },
  yukari: {
    chest: [-3, 0, 4], head: [0, -10, 4],
    L: { hand: [1.7, 8.3, -1.1], elbow: [6, 8.5, 0.5], twist: 0, curl: 30 },
    R: RELAX_R, legL: STAND_L, legR: STAND_R,
  },
  adim: {
    hips: [0, -5, 0], chest: [2, 8, 0], head: [0, -3, 0],
    L: { hand: [2.35, 1.0, -1.4], elbow: [3.5, 3, -5], twist: -60, curl: 28 },
    R: { hand: [-2.2, 1.35, 2.3], elbow: [-3.5, 2, -4], twist: -60, curl: 28 },
    legL: { foot: [0.85, -7.4, 1.75], knee: [1.1, -3, 5], yaw: 4 },
    legR: { foot: [-0.95, -7.05, -2.2], knee: [-1.2, -3.5, 4], yaw: -6, lift: 30 },
  },
};

export type HandleId = 'handL' | 'handR' | 'elbowL' | 'elbowR' | 'footL' | 'footR' | 'kneeL' | 'kneeR' | 'head' | 'chest';
export const HANDLES: HandleId[] = ['head', 'chest', 'elbowL', 'elbowR', 'handL', 'handR', 'kneeL', 'kneeR', 'footL', 'footR'];

interface State {
  v: Record<'hips' | 'chest' | 'head' | 'handL' | 'handR' | 'elbowL' | 'elbowR' | 'footL' | 'footR' | 'kneeL' | 'kneeR', THREE.Vector3>;
  n: Record<string, number>;
}
const vec = (a: V3 = [0, 0, 0]) => new THREE.Vector3(...a);
function toState(p: Pose): State {
  return {
    v: {
      hips: vec(p.hips), chest: vec(p.chest), head: vec(p.head),
      handL: vec(p.L.hand), handR: vec(p.R.hand), elbowL: vec(p.L.elbow), elbowR: vec(p.R.elbow),
      footL: vec(p.legL.foot), footR: vec(p.legR.foot), kneeL: vec(p.legL.knee), kneeR: vec(p.legR.knee),
    },
    n: {
      twistL: p.L.twist ?? 0, twistR: p.R.twist ?? 0, bendL: p.L.bend ?? 0, bendR: p.R.bend ?? 0,
      curlL: p.L.curl ?? 20, curlR: p.R.curl ?? 20, yawL: p.legL.yaw ?? 0, yawR: p.legR.yaw ?? 0,
      liftL: p.legL.lift ?? 0, liftR: p.legR.lift ?? 0,
    },
  };
}
const clone = (s: State): State => ({
  v: Object.fromEntries(Object.entries(s.v).map(([k, x]) => [k, x.clone()])) as State['v'],
  n: { ...s.n },
});

const DEG = Math.PI / 180;
const SPINE = ['spine04', 'spine03', 'spine02', 'spine01'];
const FLOOR = -7.46;
const SPREAD = 1.2;

// Pozlar bu omuz konumu ve kol boyuna göre yazıldı; her gövdeye kendi ölçüsüyle uyarlanır.
interface Build { shoulder: THREE.Vector3; arm: number }
const REF: Build = { shoulder: new THREE.Vector3(1.68, 5.25, 0.15), arm: 4.54 };
function refit(s: State, a: Build, b: Build): State {
  for (const [side, k] of [['L', 1], ['R', -1]] as const) {
    const m = new THREE.Vector3(k, 1, 1);
    const from = a.shoulder.clone().multiply(m), to = b.shoulder.clone().multiply(m);
    s.v[`hand${side}`].sub(from).multiplyScalar(b.arm / a.arm).add(to);
    s.v[`elbow${side}`].sub(from).add(to);
  }
  return s;
}

export class Poser {
  private build: Build;
  private cur: State;
  private from: State | null = null;
  private to: State | null = null;
  private t = 1;
  private body: Body;
  breathe = true;
  constructor(body: Body) {
    this.body = body;
    const r = body.rest;
    this.build = {
      shoulder: r.upperarm01L.clone(),
      arm: r.upperarm01L.distanceTo(r.lowerarm01L) + r.lowerarm01L.distanceTo(r.wristL),
    };
    this.cur = refit(toState(POSES.dogal), REF, this.build);
    this.apply(0);
  }

  /** Cinsiyet değişince duruş korunsun. */
  copyFrom(o: Poser) {
    this.cur = refit(clone(o.to ?? o.cur), o.build, this.build);
    this.apply(0);
  }

  setPose(key: string, animate = true) {
    const p = POSES[key];
    if (!p) return;
    if (!animate) { this.cur = refit(toState(p), REF, this.build); this.to = null; this.apply(0); return; }
    this.from = clone(this.cur);
    this.to = refit(toState(p), REF, this.build);
    this.t = 0;
  }

  update(dt: number, time: number) {
    if (this.to && this.from) {
      this.t = Math.min(1, this.t + dt / 0.75);
      const e = this.t < 0.5 ? 4 * this.t ** 3 : 1 - (-2 * this.t + 2) ** 3 / 2;
      for (const k of Object.keys(this.cur.v) as (keyof State['v'])[]) this.cur.v[k].lerpVectors(this.from.v[k], this.to.v[k], e);
      for (const k of Object.keys(this.cur.n)) this.cur.n[k] = this.from.n[k] + (this.to.n[k] - this.from.n[k]) * e;
      if (this.t >= 1) this.from = this.to = null;
    }
    this.apply(this.breathe ? Math.sin(time * 1.5) : 0);
  }

  handle(id: HandleId, out = new THREE.Vector3()) {
    const b = this.body.bones;
    const s = id.slice(-1);
    if (id === 'head') return this.modelPos(b.head, out).add(this.tmp.set(0, 0.9, 0.5));
    if (id === 'chest') return this.modelPos(b.spine01, out).add(this.tmp.set(0, 0.2, 1.3));
    const bone = { hand: 'wrist', elbow: 'lowerarm01', foot: 'foot', knee: 'lowerleg01' }[id.slice(0, -1)]!;
    return this.modelPos(b[bone + s], out);
  }

  /** Sürükleme: hedef model uzayında `p`; `view` = kamera önde (+1) mi arkada (-1) mı. */
  drag(id: HandleId, p: THREE.Vector3, view: 1 | -1 = 1) {
    this.from = this.to = null;
    const v = this.cur.v;
    const s = id.slice(-1) as 'L' | 'R';
    const side = s === 'L' ? 1 : -1;
    if (id === 'head' || id === 'chest') {
      const pivot = this.modelPos(this.body.bones[id === 'head' ? 'neck01' : 'spine04'], new THREE.Vector3());
      const d = p.clone().sub(pivot);
      const yawR = Math.atan2(d.x, id === 'head' ? 1.6 : 2.6) / DEG;
      if (id === 'head') {
        v.head.set(THREE.MathUtils.clamp((2.0 - d.y) * 28, -32, 30), THREE.MathUtils.clamp(yawR * 1.4, -62, 62), 0);
      } else {
        v.chest.set(THREE.MathUtils.clamp((3.2 - d.y) * 16, -16, 34), THREE.MathUtils.clamp(yawR * 0.7, -32, 32), THREE.MathUtils.clamp(-d.x * 5, -16, 16));
      }
      return;
    }
    if (id.startsWith('elbow')) {
      // dirseği tutunca kol onunla gelsin: el de aynı kadar taşınır
      const now = this.handle(id);
      const delta = p.clone().sub(now);
      const sh = this.modelPos(this.body.bones['upperarm01' + s], new THREE.Vector3());
      const want = p.clone();
      this.outOfTorso(want, 0.45, view);
      v[`elbow${s}`].copy(want).sub(sh).setLength(6).add(sh);
      v[`hand${s}`].add(delta);
      this.outOfTorso(v[`hand${s}`], 0.35, view);
      this.reach(s, 'arm');
    } else if (id.startsWith('hand')) {
      v[`hand${s}`].copy(p);
      this.outOfTorso(v[`hand${s}`], 0.35, view);
      this.reach(s, 'arm');
      // el öne geldikçe dirsek arkadan yana döner; ön kol yine gövdeye giriyorsa el öne çıkar
      const front = THREE.MathUtils.smoothstep(v[`hand${s}`].z, 0.6, 2.2);
      v[`elbow${s}`].set(side * (4 + 2.5 * front), 2.4, -3 + 3 * front);
      this.clearForearm(s, view);
    } else if (id.startsWith('knee')) {
      const hip = this.modelPos(this.body.bones['upperleg01' + s], new THREE.Vector3());
      const d = p.clone().sub(hip);
      d.z = Math.max(d.z, 0.4); // diz arkaya kırılmaz
      v[`knee${s}`].copy(d.setLength(7).add(hip));
      const up = p.y - this.handle(id).y;
      if (up > 0 || v[`foot${s}`].y > FLOOR) v[`foot${s}`].y = THREE.MathUtils.clamp(v[`foot${s}`].y + up, FLOOR, 0);
    } else {
      const f = v[`foot${s}`].copy(p);
      f.y = THREE.MathUtils.clamp(f.y, FLOOR, 1.5);
      f.x = side * Math.max(f.x * side, 0.35); // bacaklar birbirinin içinden geçmesin
      this.reach(s, 'leg');
    }
    this.cur.n[`lift${s}`] = THREE.MathUtils.clamp((v[`foot${s}`].y - FLOOR) * 12, 0, 35);
  }

  private tmp = new THREE.Vector3();
  private inv = new THREE.Matrix4();
  private modelPos(b: THREE.Object3D, out: THREE.Vector3) {
    this.inv.copy(this.body.group.matrixWorld).invert();
    return b.getWorldPosition(out).applyMatrix4(this.inv);
  }
  /** Hedefi uzvun boyuna kırpar; yoksa fare geri gelirken "ölü bölge" oluşur. */
  private reach(s: 'L' | 'R', limb: 'arm' | 'leg') {
    const r = this.body.rest;
    const [a, b, c] = (limb === 'arm' ? ['upperarm01', 'lowerarm01', 'wrist'] : ['upperleg01', 'lowerleg01', 'foot']).map((n) => r[n + s]);
    const len = (a.distanceTo(b) + b.distanceTo(c)) * 0.995;
    const o = this.modelPos(this.body.bones[(limb === 'arm' ? 'upperarm01' : 'upperleg01') + s], new THREE.Vector3());
    const t = this.cur.v[`${limb === 'arm' ? 'hand' : 'foot'}${s}`].sub(o);
    t.clampLength(1.1, len).add(o);
  }
  private clearForearm(s: 'L' | 'R', view: 1 | -1) {
    const h = this.cur.v[`hand${s}`];
    const a = new THREE.Vector3(), b = new THREE.Vector3(), m = new THREE.Vector3();
    for (let i = 0; i < 10; i++) {
      this.apply(0);
      this.handle(`elbow${s}`, a);
      this.handle(`hand${s}`, b);
      const deep = [0.25, 0.5, 0.75].some((t) => this.inTorso(m.lerpVectors(a, b, t), 0.4));
      if (!deep) return;
      h.z += 0.3 * view;
      this.reach(s, 'arm');
    }
  }
  private inTorso(p: THREE.Vector3, pad: number) {
    return p.y < 5 && p.y > -1.2 && Math.hypot(p.x / (1.6 + pad), (p.z - 0.4) / (1.1 + pad)) < 1;
  }
  /** Gövdenin içine giren hedefi bakan kişinin tarafına çıkarır: el sırtın arkasına kaçmaz. */
  private outOfTorso(p: THREE.Vector3, pad: number, view: 1 | -1) {
    if (p.y > 5.4 || p.y < -1.2) return;
    const rx = 1.75 + pad, rz = 1.25 + pad, z0 = 0.4;
    const k = p.x / rx;
    if (Math.abs(k) >= 1) return;
    const surface = z0 + view * rz * Math.sqrt(1 - k * k);
    if ((p.z - surface) * view < 0) p.z = surface;
  }

  // ------------------------------------------------------------ iskelete yazma
  private q = new THREE.Quaternion();
  private worldQ: Record<string, THREE.Quaternion> = {};
  private setWorld(name: string, parent: THREE.Quaternion, world: THREE.Quaternion) {
    this.body.bones[name].quaternion.copy(parent).invert().multiply(world);
  }
  private basis(x: THREE.Vector3, z: THREE.Vector3) {
    const X = x.clone().normalize();
    const Z = z.clone().addScaledVector(X, -z.dot(X)).normalize();
    return new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, new THREE.Vector3().crossVectors(Z, X), Z));
  }
  private limb(names: [string, string, string], parentQ: THREE.Quaternion, target: THREE.Vector3, pole: THREE.Vector3) {
    const r = this.body.rest;
    const [A, B, C] = names.map((n) => r[n]);
    const u0 = B.clone().sub(A), l0 = C.clone().sub(B);
    const n0 = u0.clone().cross(l0);
    const a = u0.length(), b = l0.length();
    const o = this.modelPos(this.body.bones[names[0]], new THREE.Vector3());
    const dir = target.clone().sub(o);
    const d = THREE.MathUtils.clamp(dir.length(), Math.abs(a - b) + 0.3, (a + b) * 0.997);
    dir.normalize();
    const pl = pole.clone().sub(o);
    pl.addScaledVector(dir, -pl.dot(dir)).normalize();
    const x = (a * a - b * b + d * d) / (2 * d);
    const mid = dir.clone().multiplyScalar(x).addScaledVector(pl, Math.sqrt(Math.max(a * a - x * x, 0)));
    const low = dir.clone().multiplyScalar(d).sub(mid);
    const n1 = mid.clone().cross(low);
    const qu = this.basis(mid, n1).multiply(this.basis(u0, n0).invert());
    const ql = this.basis(low, n1).multiply(this.basis(l0, n0).invert());
    // Eksen etrafındaki burulmayı uzvun ucuna doğru yay: hepsi kökte olursa omuz/kasık derisi
    // "şeker kâğıdı" gibi kıvrılıp keskin bir çizgi yapıyor.
    const localFrom = u0.clone().normalize().applyQuaternion(parentQ);
    const swing = new THREE.Quaternion().setFromUnitVectors(localFrom, mid.clone().normalize()).multiply(parentQ);
    const near = swing.clone().slerp(qu, 0.3);
    const far = names[0].replace('01', '02');
    this.setWorld(names[0], parentQ, near);
    this.setWorld(far, near, swing.clone().slerp(qu, 0.85));
    this.setWorld(names[1], swing.clone().slerp(qu, 0.85), ql);
    return { q: ql, axis: low.normalize(), n: n1.normalize() };
  }
  private euler(v: THREE.Vector3, k = 1) {
    return new THREE.Quaternion().setFromEuler(new THREE.Euler(v.x * DEG * k, v.y * DEG * k, v.z * DEG * k, 'YXZ'));
  }

  private apply(breath: number) {
    const { bones, group, rest } = this.body;
    const { v, n } = this.cur;
    // kalça: ayaklar yetişemiyorsa gövde alçalır
    bones.root.position.copy(rest.root);
    const legs = rest.upperleg01L.distanceTo(rest.lowerleg01L) + rest.lowerleg01L.distanceTo(rest.footL);
    let drop = 0;
    const planted = (['L', 'R'] as const).filter((s) => v[`foot${s}`].y < FLOOR + 0.6);
    for (const s of planted) {
      const h = rest['upperleg01' + s], f = v[`foot${s}`];
      const flat = Math.min(Math.hypot(f.x - h.x, f.z - h.z), legs * 0.8);
      drop = Math.max(drop, h.y - f.y - Math.sqrt((legs * 0.992) ** 2 - flat ** 2));
    }
    bones.root.position.y -= drop;
    const hips = this.euler(v.hips);
    bones.root.quaternion.copy(hips);
    const part = this.euler(v.chest, 1 / SPINE.length);
    const chest = hips.clone();
    SPINE.forEach((b) => { bones[b].quaternion.copy(part); chest.multiply(part); });
    bones.spine01.quaternion.multiply(this.q.setFromAxisAngle(new THREE.Vector3(1, 0, 0), -breath * 0.006));
    chest.multiply(this.q);
    const nk = this.euler(v.head, 1 / 3);
    for (const b of ['neck01', 'neck03', 'head']) bones[b].quaternion.copy(nk);
    // omuz: el yukarı kalktıkça köprücük kemiği de kalkar
    const shoulderQ: Record<string, THREE.Quaternion> = {};
    for (const s of ['L', 'R'] as const) {
      const side = s === 'L' ? 1 : -1;
      const h = v[`hand${s}`];
      const raise = THREE.MathUtils.smoothstep(h.y, 3.5, 9) * 24 - THREE.MathUtils.smoothstep(-h.y, -2.5, 0) * 3 + breath * 0.35;
      const fwd = THREE.MathUtils.clamp(h.z, -2, 4) * 2;
      const cq = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, -side * fwd * DEG, side * raise * DEG));
      bones['clavicle' + s].quaternion.copy(cq);
      shoulderQ[s] = chest.clone().multiply(cq);
      bones['shoulder01' + s].quaternion.identity();
    }
    group.updateMatrixWorld(true);
    for (const s of ['L', 'R'] as const) {
      const side = s === 'L' ? 1 : -1;
      const hand = v[`hand${s}`].clone(); hand.y += breath * 0.02;
      // omuz kası kolun dönüşünün üçte birini üstlenir
      const sh = this.modelPos(bones['upperarm01' + s], new THREE.Vector3());
      const rd = rest['lowerarm01' + s].clone().sub(rest['upperarm01' + s]).normalize().applyQuaternion(shoulderQ[s]);
      const td = hand.clone().sub(sh).normalize();
      const share = new THREE.Quaternion().slerp(new THREE.Quaternion().setFromUnitVectors(rd, td), 0.3);
      const sq = share.multiply(shoulderQ[s]);
      this.setWorld('shoulder01' + s, shoulderQ[s], sq);
      group.updateMatrixWorld(true);
      const arm = this.limb([`upperarm01${s}`, `lowerarm01${s}`, `wrist${s}`], sq, hand.clone(), v[`elbow${s}`]);
      // ön kol dönüşü iki kemiğe bölünür, bilek burkulmuş görünmez
      const tw = n[`twist${s}`] * side * DEG;
      const mid = new THREE.Quaternion().setFromAxisAngle(arm.axis, tw * 0.5).multiply(arm.q);
      this.setWorld(`lowerarm02${s}`, arm.q, mid);
      const hq = new THREE.Quaternion().setFromAxisAngle(arm.n, n[`bend${s}`] * DEG)
        .multiply(new THREE.Quaternion().setFromAxisAngle(arm.axis, tw)).multiply(arm.q);
      this.setWorld(`wrist${s}`, mid, hq);
      this.fingers(s, n[`curl${s}`]);

      const leg = this.limb([`upperleg01${s}`, `lowerleg01${s}`, `foot${s}`], hips, v[`foot${s}`], v[`knee${s}`]);
      const lift = n[`lift${s}`];
      const fq = new THREE.Quaternion().setFromEuler(new THREE.Euler(lift * DEG, (n[`yaw${s}`] - this.restYaw(s)) * DEG, 0, 'YXZ'));
      this.setWorld(`foot${s}`, leg.q, fq);
    }
    group.updateMatrixWorld(true);
  }
  private yaw0: Record<string, number> = {};
  private restYaw(s: string) {
    return (this.yaw0[s] ??= 0);
  }
  private fingers(s: 'L' | 'R', curl: number) {
    const { bones, rest } = this.body;
    for (let f = 2; f <= 5; f++) {
      const a = rest[`finger${f}-1${s}`], b = rest[`finger${f}-2${s}`];
      // parmağın kendi bükülme ekseni: el sırtı normali × parmak yönü
      const across = rest[`finger2-1${s}`].clone().sub(rest[`finger5-1${s}`]);
      const dir = b.clone().sub(a).normalize();
      const axis = across.addScaledVector(dir, -across.dot(dir)).normalize().multiplyScalar(s === 'L' ? 1 : -1);
      const k = (curl + (f - 2) * 4) * DEG;
      // tarama pozunda parmaklar aralık; el sırtı ekseninde birbirine yaklaştır
      const back = axis.clone().cross(dir).normalize();
      const close = [0, 0, 5, 1, -4, -10][f] * SPREAD * (s === 'L' ? 1 : -1) * DEG;
      [0.7, 0.9, 0.6].forEach((m, i) => bones[`finger${f}-${i + 1}${s}`].quaternion.setFromAxisAngle(axis, k * m));
      bones[`finger${f}-1${s}`].quaternion.premultiply(this.q.setFromAxisAngle(back, close));
    }
  }
}
