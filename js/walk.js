/* ============================================================
   Blok Mawar — first-person walkthrough controller
   ------------------------------------------------------------
   WASD / arrow keys to walk, pointer-lock mouse to look.
   Collision is a simple radius-vs-AABB push-out, accelerated
   with a uniform grid so a floor with thousands of furniture
   boxes still resolves in microseconds.
   No three.js dependency — the camera object is handed in.
   ============================================================ */

const clamp = (v, lo, hi) => (v < lo ? lo : v > hi ? hi : v);

export class WalkController {
  constructor(camera, dom, opts) {
    opts = opts || {};
    this.camera = camera;
    this.dom = dom;

    this.eye = opts.eye != null ? opts.eye : 1.62;
    this.floorY = opts.floorY != null ? opts.floorY : 0.3;
    this.groundY = opts.groundY || null; // e.g. stair ramps
    this.radius = opts.radius != null ? opts.radius : 0.33;
    this.speed = opts.speed != null ? opts.speed : 3.3;
    this.sens = opts.sens != null ? opts.sens : 0.0022;
    this.pitchLimit = 1.42;
    this.bounds = opts.bounds || {
      minX: -35,
      maxX: 35,
      minZ: -17.5,
      maxZ: 17.5,
    };

    this.yaw = 0;
    this.pitch = 0;
    this.pos = { x: 0, z: 0 };
    this.vel = { x: 0, z: 0 };

    /* game-feel: head bob, strafe lean, sprint FOV kick */
    this.bobPhase = 0;
    this.bobX = 0;
    this.bobY = 0;
    this.bobTX = 0;
    this.bobTY = 0;
    this.roll = 0;
    this.fovBoost = 0;

    this.keys = new Set();
    this.grid = new Map();
    this.cell = 4;
    this.count = 0;

    /* optional ascent cap (stair flights): a move that would climb the
       ground height past this value is blocked, like an invisible wall —
       retreat and flat/downhill moves stay free. null = uncapped. */
    this.maxGround = opts.maxGround != null ? opts.maxGround : null;
    /* optional ceiling for the eye height (stairwells under a slab) */
    this.eyeCap = opts.eyeCap != null ? opts.eyeCap : null;

    this.enabled = false;
    this.frozen = false; // true while a dialog owns the keyboard
    this.locked = false;
    this.onLockChange = opts.onLockChange || null;

    this._bind();
  }

  /* ---------- collision data ---------- */

  /** colliders: array of { x1, z1, x2, z2 } in world metres */
  setColliders(list) {
    this.grid = new Map();
    this.count = list ? list.length : 0;
    const c = this.cell;
    (list || []).forEach((b, i) => {
      const ix0 = Math.floor(b.x1 / c),
        ix1 = Math.floor(b.x2 / c);
      const iz0 = Math.floor(b.z1 / c),
        iz1 = Math.floor(b.z2 / c);
      for (let ix = ix0; ix <= ix1; ix++) {
        for (let iz = iz0; iz <= iz1; iz++) {
          const k = (ix * 73856093) ^ (iz * 19349663);
          let arr = this.grid.get(k);
          if (!arr) {
            arr = [];
            this.grid.set(k, arr);
          }
          arr.push(b);
        }
      }
    });
  }

  _near(px, pz) {
    const c = this.cell;
    const ix = Math.floor(px / c),
      iz = Math.floor(pz / c);
    const out = [];
    for (let dx = -1; dx <= 1; dx++) {
      for (let dz = -1; dz <= 1; dz++) {
        const arr = this.grid.get(
          ((ix + dx) * 73856093) ^ ((iz + dz) * 19349663),
        );
        if (arr) for (let i = 0; i < arr.length; i++) out.push(arr[i]);
      }
    }
    return out;
  }

  _resolve(px, pz) {
    const R = this.radius;
    const list = this._near(px, pz);
    for (let i = 0; i < list.length; i++) {
      const b = list[i];
      const cx = clamp(px, b.x1, b.x2);
      const cz = clamp(pz, b.z1, b.z2);
      const dx = px - cx,
        dz = pz - cz;
      const d2 = dx * dx + dz * dz;
      if (d2 >= R * R) continue;
      if (d2 > 1e-8) {
        const d = Math.sqrt(d2);
        px = cx + (dx / d) * R;
        pz = cz + (dz / d) * R;
      } else {
        /* centre is inside the box — exit via the thinnest side */
        const l = px - b.x1,
          r = b.x2 - px,
          t = pz - b.z1,
          bt = b.z2 - pz;
        const m = Math.min(l, r, t, bt);
        if (m === l) px = b.x1 - R;
        else if (m === r) px = b.x2 + R;
        else if (m === t) pz = b.z1 - R;
        else pz = b.z2 + R;
      }
    }
    return [px, pz];
  }

  /* ---------- input ---------- */

  _bind() {
    this._onKeyDown = (e) => {
      if (!this.enabled) return;
      const k = e.key.toLowerCase();
      this.keys.add(k);
      if (["arrowup", "arrowdown", "arrowleft", "arrowright", " "].includes(k))
        e.preventDefault();
    };
    this._onKeyUp = (e) => this.keys.delete(e.key.toLowerCase());
    this._onBlur = () => this.keys.clear();

    this._onMouseMove = (e) => {
      if (!this.enabled || !this.locked) return;
      this.yaw -= e.movementX * this.sens;
      this.pitch = clamp(
        this.pitch - e.movementY * this.sens,
        -this.pitchLimit,
        this.pitchLimit,
      );
    };

    this._onLockChange = () => {
      this.locked = document.pointerLockElement === this.dom;
      if (!this.locked) this.keys.clear();
      if (this.onLockChange) this.onLockChange(this.locked);
    };

    this._onClick = () => {
      if (this.enabled && !this.locked && this.dom.requestPointerLock) {
        this.dom.requestPointerLock();
      }
    };

    window.addEventListener("keydown", this._onKeyDown);
    window.addEventListener("keyup", this._onKeyUp);
    window.addEventListener("blur", this._onBlur);
    document.addEventListener("mousemove", this._onMouseMove);
    document.addEventListener("pointerlockchange", this._onLockChange);
    this.dom.addEventListener("click", this._onClick);
  }

  dispose() {
    window.removeEventListener("keydown", this._onKeyDown);
    window.removeEventListener("keyup", this._onKeyUp);
    window.removeEventListener("blur", this._onBlur);
    document.removeEventListener("mousemove", this._onMouseMove);
    document.removeEventListener("pointerlockchange", this._onLockChange);
    this.dom.removeEventListener("click", this._onClick);
    if (document.pointerLockElement === this.dom) document.exitPointerLock();
  }

  /* ---------- state ---------- */

  setEnabled(on) {
    this.enabled = on;
    if (!on) {
      this.keys.clear();
      if (document.pointerLockElement === this.dom) document.exitPointerLock();
    }
    if (on) this._apply();
  }

  spawn(x, z, yaw, pitch) {
    this.pos.x = x;
    this.pos.z = z;
    this.vel.x = 0;
    this.vel.z = 0;
    this.yaw = yaw != null ? yaw : 0;
    this.pitch = pitch != null ? pitch : 0;
    this._apply();
  }

  /** walkable surface height under the player (stairs ramp upward) */
  floorAt(x, z) {
    return this.groundY ? this.groundY(x, z) : this.floorY;
  }

  _apply() {
    /* the bob sways along the camera's right vector so it reads as
       footsteps rather than a vertical wobble */
    const cy = Math.cos(this.yaw),
      sy = Math.sin(this.yaw);
    let eyeY = this.floorAt(this.pos.x, this.pos.z) + this.eye;
    /* optional eye cap: on stair flights the ground can rise above where
       the eye is allowed to go (a ceiling above); clamp the eye, not the
       walker, so the ground bookkeeping stays truthful */
    if (this.eyeCap != null && eyeY > this.eyeCap) eyeY = this.eyeCap;
    this.camera.position.set(
      this.pos.x + cy * this.bobX,
      eyeY + this.bobY,
      this.pos.z - sy * this.bobX,
    );
    this.camera.rotation.set(this.pitch, this.yaw, this.roll, "YXZ");
  }

  /** world-space flat forward vector of the camera */
  forward() {
    return { x: -Math.sin(this.yaw), z: -Math.cos(this.yaw) };
  }

  /* ---------- per-frame ---------- */

  update(dt) {
    if (!this.enabled) return;
    if (this.frozen) {
      /* a dialog owns the keys — coast to a stop instead of walking */
      this.vel.x *= 0.8;
      this.vel.z *= 0.8;
      this.bobY += (0 - this.bobY) * 0.2;
      this.bobX += (0 - this.bobX) * 0.2;
      this.roll += (0 - this.roll) * 0.2;
      this.fovBoost += (0 - this.fovBoost) * 0.12;
      this._apply();
      return;
    }
    dt = Math.min(dt, 0.06);

    const K = this.keys;
    const f =
      (K.has("w") || K.has("arrowup") ? 1 : 0) -
      (K.has("s") || K.has("arrowdown") ? 1 : 0);
    const s =
      (K.has("d") || K.has("arrowright") ? 1 : 0) -
      (K.has("a") || K.has("arrowleft") ? 1 : 0);
    const running = K.has("shift");
    const sp = running ? this.speed * 1.85 : this.speed;

    const sy = Math.sin(this.yaw),
      cy = Math.cos(this.yaw);
    /* camera forward is (-sin, -cos); right is (cos, -sin) */
    let tx = (-sy * f + cy * s) * sp;
    let tz = (-cy * f - sy * s) * sp;
    const mag = Math.hypot(tx, tz);
    if (mag > sp) {
      tx = (tx / mag) * sp;
      tz = (tz / mag) * sp;
    }

    /* acceleration on input, a longer glide to a stop — reads as inertia */
    const moving = tx !== 0 || tz !== 0;
    const rate = moving ? 11 : 7.5;
    const k = Math.min(1, dt * rate);
    this.vel.x += (tx - this.vel.x) * k;
    this.vel.z += (tz - this.vel.z) * k;

    let px = this.pos.x + this.vel.x * dt;
    let pz = this.pos.z + this.vel.z * dt;

    /* never leave the building envelope */
    const R = this.radius,
      B = this.bounds;
    px = clamp(px, B.minX + R, B.maxX - R);
    pz = clamp(pz, B.minZ + R, B.maxZ - R);

    const solved = this._resolve(px, pz);
    px = solved[0];
    pz = solved[1];

    /* ascent cap: refuse moves that climb the ground past maxGround —
       like a wall. Descending or moving on flat/lower ground stays free,
       which is what lets the walker retreat from the top of a flight. */
    if (this.maxGround != null && this.groundY) {
      const g0 = this.groundY(this.pos.x, this.pos.z);
      const g1 = this.groundY(px, pz);
      if (g1 > this.maxGround && g1 > g0 + 0.001) {
        px = this.pos.x;
        pz = this.pos.z;
        this.vel.x = 0;
        this.vel.z = 0;
      }
    }

    this.pos.x = px;
    this.pos.z = pz;

    /* ---- game feel ---- */
    const hSpeed = Math.hypot(this.vel.x, this.vel.z);
    const ratio = Math.min(1, hSpeed / (this.speed * 1.15));

    if (ratio > 0.02) {
      /* stride rate rises a little with speed, like a game walk cycle */
      this.bobPhase += dt * (running ? 13.2 : 8.8) * (0.6 + ratio * 0.7);
      const amp = Math.min(1, ratio * 1.3);
      this.bobTY = Math.sin(this.bobPhase) * 0.043 * amp;
      this.bobTX = Math.cos(this.bobPhase * 0.5) * 0.023 * amp;
    } else {
      this.bobTY = 0;
      this.bobTX = 0;
    }
    const bl = Math.min(1, dt * 10);
    this.bobY += (this.bobTY - this.bobY) * bl;
    this.bobX += (this.bobTX - this.bobX) * bl;

    /* lean into a strafe */
    const rollTarget = -s * 0.032 * ratio;
    this.roll += (rollTarget - this.roll) * Math.min(1, dt * 8);

    /* sprint widens the view, smoothed so it never snaps */
    const boostTarget = running && ratio > 0.35 ? 1 : 0;
    this.fovBoost += (boostTarget - this.fovBoost) * Math.min(1, dt * 3.4);

    this._apply();
  }
}
