/**
 * İskeletli heykeli yükler ve malzemesini kurar.
 * GLB'leri tools/movable-bodies/build.py üretir. Birim: 1 = 10 cm.
 */
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export interface Body {
  group: THREE.Group;
  skin: THREE.SkinnedMesh;
  bones: Record<string, THREE.Bone>;
  /** Dinlenme pozundaki eklem konumları (model uzayı). */
  rest: Record<string, THREE.Vector3>;
  tattoo: TattooUniforms;
}

export interface TattooUniforms {
  uTattoo: { value: THREE.Texture | null };
  uTattooOn: { value: number };
  uTattooOpacity: { value: number };
}

const texLoader = new THREE.TextureLoader();
let detail: THREE.Texture | null = null;
function detailTexture() {
  if (!detail) {
    detail = texLoader.load('/models/skin-detail.webp');
    detail.wrapS = detail.wrapT = THREE.RepeatWrapping;
    detail.anisotropy = 8;
  }
  return detail;
}

// Köşe başına ek nitelikler: aExtra = (ortam kapanması, boş), aTattoo = (u, v, geçerli)
const VERT_PARS = /* glsl */ `
attribute vec2 aExtra;
varying vec2 vExtra;
varying vec3 vRest;
#ifdef HAS_TATTOO
attribute vec3 aTattoo;
varying vec3 vTattoo;
#endif
`;
const VERT_MAIN = /* glsl */ `
vExtra = aExtra;
vRest = position;
#ifdef HAS_TATTOO
vTattoo = aTattoo;
#endif
`;

function injectVertex(shader: { vertexShader: string }) {
  shader.vertexShader = shader.vertexShader
    .replace('#include <common>', `#include <common>\n${VERT_PARS}`)
    .replace('#include <begin_vertex>', `#include <begin_vertex>\n${VERT_MAIN}`);
}

function stoneMaterial(tattoo: TattooUniforms) {
  // mat, sıcak beyaz taş: mürekkep rengi en doğru burada okunur
  const mat = new THREE.MeshStandardMaterial({ color: 0xb9ad9b, roughness: 0.7, metalness: 0 });
  mat.defines = { ...mat.defines, HAS_TATTOO: '' };
  mat.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, tattoo, { uDetail: { value: detailTexture() } });
    injectVertex(shader);
    shader.fragmentShader = shader.fragmentShader
      .replace(
        '#include <common>',
        /* glsl */ `#include <common>
        uniform sampler2D uDetail;
        uniform sampler2D uTattoo;
        uniform float uTattooOn;
        uniform float uTattooOpacity;
        varying vec2 vExtra;
        varying vec3 vRest;
        varying vec3 vTattoo;
        float inkAmount = 0.0;`
      )
      .replace(
        '#include <map_fragment>',
        /* glsl */ `#include <map_fragment>
        {
          // taşın hafif bulutu ve ince tanesi; girintiler nötr koyulaşır
          float cloud = texture2D( uDetail, vRest.xy * 0.11 + vRest.z * 0.07 ).b - 0.5;
          float grain = texture2D( uDetail, vRest.xy * 0.9 + vRest.z * 0.6 ).b - 0.5;
          diffuseColor.rgb *= 1.0 + cloud * 0.10 + grain * 0.05;
          diffuseColor.rgb *= pow( clamp( vExtra.x, 0.0, 1.0 ), 1.7 );
          if ( uTattooOn > 0.5 && vTattoo.z > 0.995 ) {
            vec2 tuv = vTattoo.xy;
            // Gövdenin arkasında iki ucun buluştuğu dikişte uv sıçrar; orada çizme.
            float stretch = length( fwidth( tuv ) ) / max( length( fwidth( vRest ) ), 1e-5 );
            vec2 inside = step( vec2( 0.0 ), tuv ) * step( tuv, vec2( 1.0 ) );
            if ( inside.x * inside.y > 0.5 && stretch < 3.0 ) {
              vec4 ink = texture2D( uTattoo, tuv );
              inkAmount = pow( ink.a, 0.72 ) * uTattooOpacity; // ince çizgiler uzaktan silinmesin
              // Mürekkep yüzeye işlemiş gibi: altındaki renk hafifçe görünür.
              vec3 under = ink.rgb * 0.9 + diffuseColor.rgb * 0.07;
              diffuseColor.rgb = mix( diffuseColor.rgb, under, inkAmount );
            }
          }
        }`
      )
      .replace(
        '#include <roughnessmap_fragment>',
        /* glsl */ `#include <roughnessmap_fragment>
        {
          float r1 = texture2D( uDetail, vRest.xy * 0.9 ).b;
          float r2 = texture2D( uDetail, vRest.xy * 0.13 ).b;
          roughnessFactor = clamp( roughnessFactor + ( r1 - 0.5 ) * 0.22 + ( r2 - 0.5 ) * 0.16, 0.3, 0.95 );
        }`
      );
  };
  return mat;
}

function build(gltf: { scene: THREE.Group }): Body {
  const tattoo: TattooUniforms = {
    uTattoo: { value: null },
    uTattooOn: { value: 0 },
    uTattooOpacity: { value: 0.92 },
  };
  const group = new THREE.Group();
  group.add(gltf.scene);
  const bones: Record<string, THREE.Bone> = {};
  const rest: Record<string, THREE.Vector3> = {};
  let skin!: THREE.SkinnedMesh;
  group.updateMatrixWorld(true);
  gltf.scene.traverse((o) => {
    if ((o as THREE.Bone).isBone) {
      // GLTFLoader noktayı addan siliyor: "wrist.L" -> "wristL"
      bones[o.name] = o as THREE.Bone;
      rest[o.name] = o.getWorldPosition(new THREE.Vector3());
      return;
    }
    const m = o as THREE.SkinnedMesh;
    if (!m.isMesh) return;
    m.frustumCulled = false;
    m.castShadow = true;
    m.receiveShadow = true;
    const geo = m.geometry;
    if (geo.attributes.uv1) geo.setAttribute('aExtra', geo.attributes.uv1);
    geo.setAttribute('aTattoo', new THREE.BufferAttribute(new Float32Array(geo.attributes.position.count * 3), 3));
    if (m.name === 'body') {
      m.material = stoneMaterial(tattoo);
      skin = m;
    } else {
      // göz küreleri: dövme almaz
      m.material = stoneMaterial({ ...tattoo, uTattooOn: { value: 0 } });
    }
  });
  return { group, skin, bones, rest, tattoo };
}

const cache = new Map<string, Promise<Body>>();
export function loadBody(url: string, onProgress?: (ratio: number) => void): Promise<Body> {
  let p = cache.get(url);
  if (!p) {
    p = new GLTFLoader()
      .loadAsync(url, (e) => e.total && onProgress?.(e.loaded / e.total))
      .then((g) => build(g as unknown as { scene: THREE.Group }));
    // ağ hatası önbelleğe yapışıp yeniden denemeyi engellemesin
    p.catch(() => cache.delete(url));
    cache.set(url, p);
  }
  return p;
}
