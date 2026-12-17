import React, { useEffect, useRef, useState } from "react";
import * as T from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import Knot from "./Knot";

export function Orbit({ paused, mode }) {
  const canvas = useRef(),
    [simple, fallback] = useState(false);
  const stop = useRef(paused);
  stop.current = paused;
  useEffect(() => {
    if (simple) return;
    const el = canvas.current,
      gl = el.getContext("webgl2", { alpha: true, antialias: true });
    if (!gl) {
      fallback(true);
      return;
    }
    const renderer = new T.WebGLRenderer({
      canvas: el,
      context: gl,
      alpha: true,
      antialias: true,
    });
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    const scene = new T.Scene(),
      camera = new T.OrthographicCamera(-2, 2, 2, -2, 0.1, 30);
    camera.position.z = 8;
    const env = new RoomEnvironment(),
      pm = new T.PMREMGenerator(renderer),
      texture = pm.fromScene(env);
    scene.environment = texture.texture;
    pm.dispose();
    env.dispose();
    const light = new T.DirectionalLight(0xffffff, 2.3);
    light.position.set(-3, 5, 4);
    scene.add(light);
    const steel = new T.MeshStandardMaterial({
        metalness: 0.83,
        roughness: 0.28,
      }),
      enamel = new T.MeshStandardMaterial({ metalness: 0.38, roughness: 0.24 });
    const group = new T.Group(),
      geo = new T.TorusGeometry(1, 0.044, 12, 96);
    scene.add(group);
    const hoops = Array.from({ length: 33 }, (_, i) => {
      const mesh = new T.Mesh(geo, Math.abs(i - 16) < 4 ? enamel : steel);
      group.add(mesh);
      return mesh;
    });
    let x = 0,
      y = 0,
      u = 0,
      v = 0,
      t = 0,
      last = 0,
      frame,
      spin = 0,
      angle = 0,
      dirty = true;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    function resize() {
      const w = el.clientWidth,
        h = el.clientHeight;
      if (!w || !h) return;
      renderer.setSize(w, h, false);
      camera.left = (-1.42 * w) / h;
      camera.right = -camera.left;
      camera.top = 1.42;
      camera.bottom = -1.42;
      camera.updateProjectionMatrix();
      dirty = true;
    }
    function palette() {
      const root = document.documentElement;
      steel.color.set(
        root.dataset.theme === "Midnight"
          ? "#cad6ea"
          : root.dataset.theme === "Burgundy"
            ? "#51152e"
            : "#303238",
      );
      enamel.color.set(
        getComputedStyle(root).getPropertyValue("--accent").trim(),
      );
      dirty = true;
    }
    function move(e) {
      const r = el.getBoundingClientRect();
      x = (e.clientX - r.left) / r.width - 0.5;
      y = (e.clientY - r.top) / r.height - 0.5;
    }
    function leave() {
      x = y = 0;
    }
    function flick() {
      spin += Math.PI;
    }
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerleave", leave);
    el.addEventListener("pointerdown", flick);
    const ro = new ResizeObserver(resize),
      mo = new MutationObserver(palette);
    ro.observe(el);
    mo.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    resize();
    palette();
    function draw(now) {
      frame = requestAnimationFrame(draw);
      const still = stop.current || reduced.matches;
      if (!dirty && (still || now - last < 32)) return;
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      dirty = false;
      if (!still) {
        t += dt;
        u += (x - u) * 0.09;
        v += (y - v) * 0.09;
        angle += (spin - angle) * 0.065;
      }
      group.rotation.set(
        0.38 + 0.25 * Math.sin(t * 0.65) + v * 1.6,
        t * 0.26 + u * 1.8 + angle,
        -0.48 + 0.18 * Math.sin(t * 0.4),
      );
      hoops.forEach((m, i) => {
        const f = (i - 16) / 16,
          a = f * 1.28;
        const radius = 1.16 * Math.cos(a);
        m.scale.set(radius, radius, 1);
        m.position.set(
          0.16 * Math.sin(4 * f + t) * Math.cos(a),
          1.08 * Math.sin(a),
          0,
        );
        m.rotation.set(
          Math.PI / 2 + 0.13 * Math.cos(a * 3 + t),
          0.14 * Math.sin(a * 3 + t),
          0,
        );
      });
      renderer.render(scene, camera);
    }
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      mo.disconnect();
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerleave", leave);
      el.removeEventListener("pointerdown", flick);
      geo.dispose();
      steel.dispose();
      enamel.dispose();
      texture.dispose();
      renderer.dispose();
    };
  }, [simple]);
  return simple ? (
    <Knot paused={paused} tier={mode === "agent" ? "big" : "small"} />
  ) : (
    <canvas
      ref={canvas}
      aria-label="Rotating metal rings. Move to tilt or tap to spin."
    />
  );
}

export function Currents({ paused }) {
  const ref = useRef();
  const stop = useRef(paused);
  stop.current = paused;
  useEffect(() => {
    const el = ref.current,
      c = el.getContext("2d"),
      reduce = matchMedia("(prefers-reduced-motion: reduce)");
    let w,
      h,
      ratio,
      color,
      ink,
      frame,
      last = 0,
      t = 0,
      x = -500,
      y = -500,
      px = x,
      py = y,
      pulse = 10,
      dirty = true;
    function resize() {
      w = el.clientWidth;
      h = el.clientHeight;
      ratio = Math.min(1.5, devicePixelRatio);
      el.width = w * ratio;
      el.height = h * ratio;
      c.scale(ratio, ratio);
      dirty = true;
    }
    function palette() {
      const css = getComputedStyle(document.documentElement);
      color = css.getPropertyValue("--accent").trim();
      ink = css.getPropertyValue("--ink").trim();
      dirty = true;
    }
    function move(e) {
      x = e.clientX;
      y = e.clientY;
    }
    function tap(e) {
      move(e);
      px = x;
      py = y;
      pulse = 0;
    }
    function draw(now) {
      frame = requestAnimationFrame(draw);
      if (!dirty && (stop.current || reduce.matches || now - last < 40)) return;
      const dt = Math.min((now - last) / 1000, 0.06);
      last = now;
      dirty = false;
      t += dt * 0.5;
      pulse += dt;
      px += (x - px) * 0.11;
      py += (y - py) * 0.11;
      c.clearRect(0, 0, w, h);
      for (let side of [-1, 1]) {
        const span = Math.min(w * 0.42, 690);
        for (let i = 0; i < 30; i++) {
          const f = i / 29;
          c.beginPath();
          for (let j = 0; j <= 90; j++) {
            const k = j / 90,
              xx = side === -1 ? k * span : w - k * span;
            let yy =
              h *
              (0.29 +
                0.17 * side +
                0.25 * f +
                0.17 * Math.sin(5 * k + t * 0.6 + side + 2 * f) +
                0.08 * Math.cos(8 * k - 1.2 * t + f * 3));
            const d = Math.hypot(xx - px, yy - py);
            yy +=
              42 * Math.exp((-d * d) / 18000) * Math.sin(t * 2 + f * 3) +
              26 * Math.exp(-Math.pow((d - 330 * pulse) / 60, 2) - pulse * 1.7);
            c.lineTo(xx, yy);
            if (
              i % 7 === 0 &&
              j === Math.floor(90 * ((t * 0.24 + i * 0.13) % 1))
            ) {
              c.fillStyle = color;
              c.globalAlpha = 0.75;
              c.fillRect(xx - 2, yy - 2, 4, 4);
            }
          }
          c.strokeStyle = i % 6 === 0 ? ink : color;
          c.globalAlpha = i % 6 === 0 ? 0.16 : 0.32;
          c.lineWidth = 0.85;
          c.stroke();
        }
      }
    }
    const ro = new ResizeObserver(resize),
      mo = new MutationObserver(palette);
    ro.observe(el);
    mo.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["data-theme"],
    });
    addEventListener("pointermove", move);
    addEventListener("pointerdown", tap);
    resize();
    palette();
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      mo.disconnect();
      removeEventListener("pointermove", move);
      removeEventListener("pointerdown", tap);
    };
  }, []);
  return <canvas className="currents" ref={ref} aria-hidden="true" />;
}
