import React, { useEffect, useRef } from "react";
import { Vector3, Euler } from "three";
import { animate } from "animejs";

// A trefoil sampled in 3D. Orthographic sections are depth-sorted before painting.
export default function Knot({ busy, tier, paused }) {
  const ref = useRef(null),
    state = useRef({});
  state.current = { busy, tier, paused };
  useEffect(() => {
    const el = ref.current,
      ctx = el.getContext("2d"),
      tau = Math.PI * 2;
    const points = Array.from({ length: 420 }, (_, i) => {
      const t = (i * tau) / 420,
        r = 2 + 0.87 * Math.cos(3 * t);
      return new Vector3(
        r * Math.cos(2 * t),
        r * Math.sin(2 * t),
        1.14 * Math.sin(3 * t),
      );
    });
    let frame,
      clock = 0,
      old = 0,
      visible = true;
    const aim = { x: 0, y: 0 },
      reduced = matchMedia("(prefers-reduced-motion: reduce)");
    function move(e) {
      const b = el.getBoundingClientRect();
      animate(aim, {
        x: e ? (e.clientX - b.left) / b.width - 0.5 : 0,
        y: e ? (e.clientY - b.top) / b.height - 0.5 : 0,
        duration: 480,
        ease: "outQuad",
      });
    }
    el.onpointermove = move;
    el.onpointerleave = () => move(null);
    function draw(now) {
      frame = requestAnimationFrame(draw);
      const { paused, busy, tier } = state.current;
      if (!visible || now - old < 33) return;
      if (!paused && !reduced.matches)
        clock += Math.min(now - old, 60) * 0.001 * (busy ? 3 : 1);
      old = now;
      const width = Math.round(el.clientWidth * Math.min(devicePixelRatio, 2));
      if (!width) return;
      if (el.width !== width) {
        el.width = width;
        el.height = Math.round((width * el.clientHeight) / el.clientWidth);
      }
      ctx.resetTransform();
      ctx.clearRect(0, 0, el.width, el.height);
      const s = Math.min(el.width / 7.45, el.height / 6.95);
      ctx.translate(el.width / 2, el.height / 2);
      ctx.scale(s, s);
      const rot = new Euler(
        0.49 + 0.22 * Math.sin(clock * 0.52) + aim.y * 0.85,
        -0.36 + 0.27 * Math.cos(clock * 0.38) + aim.x * 0.9,
        -0.43 + 0.14 * Math.sin(clock * 0.42),
      );
      const world = points.map((p) => p.clone().applyEuler(rot));
      const slices = world
        .map((p, i) => {
          const d = world[(i + 1) % world.length]
            .clone()
            .sub(world[(i + 419) % 420])
            .normalize();
          return { p, i, d };
        })
        .sort((a, b) => a.p.z - b.p.z);
      let minX = Infinity,
        minY = Infinity,
        maxX = -Infinity,
        maxY = -Infinity;
      world.forEach(({ x, y }) => {
        minX = Math.min(x, minX);
        minY = Math.min(y, minY);
        maxX = Math.max(x, maxX);
        maxY = Math.max(y, maxY);
      });
      ctx.translate(-(minX + maxX) / 2, -(minY + maxY) / 2);
      for (const { p, i, d } of slices) {
        const phase = (i + 420 - (Math.floor(clock * 13) % 420)) % 420;
        const hot =
          phase < (tier === "big" ? 116 : 72) || (phase > 282 && phase < 293);
        const a = Math.atan2(d.y, d.x),
          r = 0.574;
        ctx.save();
        ctx.translate(p.x, p.y);
        ctx.rotate(a);
        ctx.beginPath();
        ctx.ellipse(0, 0, r * Math.abs(d.z) + 0.045, r, 0, 0, tau);
        const light = ctx.createLinearGradient(-0.28, -0.55, 0.28, 0.55);
        const colors =
          hot && document.documentElement.dataset.rfTheme === "Midnight"
            ? ["#215da8", "#52b7ff", "#eafcff", "#70ccff", "#477ab1", "#344990"]
            : hot && document.documentElement.dataset.rfTheme === "Burgundy"
              ? [
                  "#481128",
                  "#a21848",
                  "#f59ba8",
                  "#bf2a5c",
                  "#711435",
                  "#4e0e26",
                ]
              : hot
                ? [
                    "#a42000",
                    "#ff5b12",
                    "#ffb070",
                    "#ff4d00",
                    "#dc2900",
                    "#842000",
                  ]
                : [
                    "#151617",
                    "#434444",
                    "#83827f",
                    "#262829",
                    "#111214",
                    "#050607",
                  ];
        const reverse = Math.cos(a) < 0;
        [0, 0.16, 0.29, 0.52, 0.84, 1].forEach((v, j) =>
          light.addColorStop(v, colors[reverse ? 5 - j : j]),
        );
        ctx.fillStyle = light;
        ctx.fill();
        ctx.lineWidth = 0.014;
        ctx.strokeStyle = hot ? "#8f2709" : "#060709";
        ctx.stroke();
        ctx.restore();
      }
    }
    const observer = new IntersectionObserver(
      ([e]) => (visible = e.isIntersecting),
    );
    observer.observe(el);
    frame = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, []);
  return (
    <canvas
      ref={ref}
      aria-label="Interactive 3D trefoil showing route selection"
    />
  );
}
