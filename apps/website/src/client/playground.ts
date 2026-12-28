/** Loose parts lean towards the pointer, can be picked up, thrown and clicked, and snap into the
 *  bag. What is in the bag travels along the strap to the chosen tool.
 *
 *  Every part has its place in the page. Only its distance from there changes, as a transform, so
 *  nothing here costs layout. The loop stops when nothing moves. */

type Part = {
  button: HTMLButtonElement;
  /** Middle and size of its cell */
  cell: { x: number; y: number; w: number; h: number };
  /** Where it lies when it is loose, seen from the cell */
  home: { x: number; y: number; r: number };
  x: number;
  y: number;
  r: number;
  s: number;
  vx: number;
  vy: number;
  vr: number;
  vs: number;
  inside: boolean;
  flying: boolean;
};
type Packet = { shape: SVGRectElement; way: number; part: number; tool: string };

const STIFF = 190;
const DAMP = 21;
const LEFT_FOR_YOU = [2, 4, 6];
const TILT = [-5, 4, -3, 6, -4, 3, 5, -6];
/** The places of the parts in the free field. Those that stay loose lie far from each other. */
const SPOTS = [4, 6, 0, 3, 5, 1, 7, 2];
const SPOTS_NARROW = [1, 4, 0, 7, 3, 2, 6, 5]; // two columns
const NUMBERS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"];

export function playground(root: HTMLElement, calm: boolean): void {
  const find = <T extends Element>(query: string) => root.querySelector<T>(query) as T;
  const field = find<HTMLElement>(".field");
  const cells = find<HTMLElement>(".cells");
  const tools = find<HTMLElement>(".tools");
  const status = find<HTMLElement>("[role=status]");
  const again = find<HTMLButtonElement>(".again");
  const lines = find<SVGSVGElement>(".lines");
  const reach = find<SVGPathElement>(".reach");
  const route = find<SVGPathElement>(".route");

  const parts: Part[] = [...cells.querySelectorAll<HTMLButtonElement>(".piece")].map((button) => ({
    button,
    cell: { x: 0, y: 0, w: 0, h: 0 },
    home: { x: 0, y: 0, r: 0 },
    x: 0,
    y: 0,
    r: 0,
    s: 1,
    vx: 0,
    vy: 0,
    vr: 0,
    vs: 0,
    inside: true,
    flying: false,
  }));
  const arrived = new Map<string, Set<number>>();
  let packets: Packet[] = [];
  let pointer: { x: number; y: number } | null = null;
  let held: { part: Part; dx: number; dy: number; moved: boolean } | null = null;
  let active: Part | null = null;
  let [end, endSpeed] = [0, 0];
  let running = false;

  const chosen = () => find<HTMLInputElement>(".tools input:checked");
  const place = (element: HTMLElement) => {
    // Without transforms: getBoundingClientRect would see where a part is now.
    let [x, y, up] = [0, 0, element as HTMLElement | null];
    while (up && up !== root) {
      x += up.offsetLeft;
      y += up.offsetTop;
      up = up.offsetParent as HTMLElement | null;
    }
    return { x, y, w: element.offsetWidth, h: element.offsetHeight };
  };

  /* Places */

  let open = { x: 0, y: 0 };
  let edge = { left: 0, right: 0, top: 0, bottom: 0 };
  let narrow = false;
  const measure = () => {
    for (const part of parts) {
      const { x, y, w, h } = place(part.button);
      part.cell = { x: x + w / 2, y: y + h / 2, w, h };
    }
    const pack = place(cells);
    edge = { left: pack.x, right: pack.x + pack.w, top: pack.y, bottom: pack.y + pack.h };
    const cell = parts[0]?.cell ?? { w: 0, h: 0 };
    open = { x: edge.right, y: edge.top + pack.h / 2 };
    const free = place(field);
    narrow = place(tools).y > edge.top + pack.h / 2;
    const columns = Math.max(1, Math.floor(free.w / (cell.w * 1.04)));
    const rows = Math.ceil(parts.length / columns);
    parts.forEach((part, n) => {
      const spot = (columns < 3 ? SPOTS_NARROW : SPOTS)[n] ?? n;
      const [column, row] = [spot % columns, Math.floor(spot / columns)];
      const [wide, high] = [free.w / columns, (free.h - 60) / rows];
      const loose = (free.w - columns * cell.w) / columns / 2;
      part.home = {
        x: free.x + (column + 0.5) * wide + Math.sin(n * 7.3) * loose * 0.7 - part.cell.x,
        y: free.y + (row + 0.5) * high + Math.cos(n * 5.1) * 9 - part.cell.y,
        r: TILT[n] ?? 0,
      };
    });
  };
  const goal = () => {
    const shape = chosen().parentElement?.querySelector<SVGElement>("svg");
    const label = place(chosen().parentElement as HTMLElement);
    const [box, outer] = [shape?.getBoundingClientRect(), root.getBoundingClientRect()];
    const left = (box?.left ?? 0) - outer.left;
    return { x: narrow ? left + 52 : left - 10, y: label.y + label.h / 2 };
  };

  /* Drawing */

  const draw = () => {
    for (const part of parts) {
      const { x, y, r, s } = part;
      const still = !x && !y && !r && s === 1;
      part.button.style.transform = still
        ? ""
        : `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) rotate(${r.toFixed(2)}deg) scale(${s.toFixed(3)})`;
    }
    const { x } = goal();
    const lane = narrow ? root.clientWidth - 6 : (edge.right + x) / 2;
    route.setAttribute("d", `M${open.x} ${open.y}H${lane}V${end}H${x}`);
    const shown = active && (!active.inside || active.flying) ? active : null;
    reach.classList.toggle("on", Boolean(shown));
    if (shown) {
      const [px, py] = [shown.cell.x + shown.x, shown.cell.y + shown.y];
      reach.setAttribute("d", `M${px} ${py}H${shown.cell.x}V${shown.cell.y}`);
    }
  };

  const fill = () => {
    for (const input of tools.querySelectorAll<HTMLInputElement>("input")) {
      const has = arrived.get(input.value);
      input.parentElement?.querySelectorAll("rect").forEach((rect, n) => {
        rect.classList.toggle("in", has?.has(n) ?? false);
      });
    }
  };

  const say = () => {
    const loose = parts.filter((part) => !part.inside).length;
    status.textContent = loose
      ? `${NUMBERS[loose]} loose ${loose === 1 ? "part" : "parts"}. Pick ${loose === 1 ? "it" : "them"} up.`
      : `All of it, in ${chosen().value}.`;
    again.textContent = loose > 3 ? "Collect" : "Scatter";
  };

  /* Handing over */

  const send = (part: number, wait = 0) => {
    const tool = chosen().value;
    if (calm) {
      arrived.set(tool, (arrived.get(tool) ?? new Set()).add(part));
      fill();
      return;
    }
    const shape = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    shape.setAttribute("width", "14");
    shape.setAttribute("height", "14");
    shape.setAttribute("rx", "3");
    shape.setAttribute("class", "packet");
    lines.append(shape);
    packets.push({ shape, way: -wait, part, tool });
    wake();
  };
  const sendAll = () => {
    const has = arrived.get(chosen().value);
    let turn = 0;
    parts.forEach((part, n) => {
      if (part.inside && !part.flying && !has?.has(n)) send(n, 40 + turn++ * 46);
      if (!part.inside) has?.delete(n);
    });
    fill();
  };

  /* Movement */

  const land = (part: Part) => {
    part.flying = false;
    part.button.classList.add("in");
    if (active === part) active = null;
    // The others feel it.
    for (const other of parts) {
      if (other === part || !other.inside || other.flying) continue;
      const [dx, dy] = [other.cell.x - part.cell.x, other.cell.y - part.cell.y];
      const near = Math.hypot(dx, dy) / part.cell.w;
      if (near > 1.7) continue;
      other.vx += (dx / part.cell.w / near) * 95;
      other.vy += (dy / part.cell.w / near) * 95;
    }
    send(parts.indexOf(part), 0);
    if (parts.every((one) => one.inside && !one.flying))
      parts.forEach((one, n) => {
        setTimeout(
          () => {
            one.vs += 1.5;
            wake();
          },
          160 + n * 38,
        );
      });
  };

  /** One small step. Returns whether anything still moves. */
  const step = (dt: number): boolean => {
    let busy = false;
    for (const part of parts) {
      let [tx, ty, tr, ts] = [0, 0, 0, 1];
      const [px, py] = [part.cell.x + part.x, part.cell.y + part.y];
      if (held?.part === part && pointer) {
        tx = pointer.x - held.dx - part.cell.x;
        ty = pointer.y - held.dy - part.cell.y;
        tr = Math.max(-9, Math.min(9, part.vx * 0.012));
        ts = 1.06;
      } else if (part.flying) {
        // Along the line: first across, then up or down.
        if (Math.abs(part.x) > part.cell.w * 0.3) ty = part.y;
      } else if (!part.inside) {
        ({ x: tx, y: ty, r: tr } = part.home);
        if (pointer) {
          const [dx, dy] = [pointer.x - px, pointer.y - py];
          const pull = Math.max(0, 1 - Math.hypot(dx, dy) / 260);
          const sign = held ? -0.34 : 0.2; // makes room for a part that is carried past
          tx += dx * pull * sign;
          ty += dy * pull * sign;
          tr *= 1 - pull;
        }
        if (active === part) ts = 1.04;
      }
      part.vx += ((tx - part.x) * STIFF - part.vx * DAMP) * dt;
      part.vy += ((ty - part.y) * STIFF - part.vy * DAMP) * dt;
      part.vr += ((tr - part.r) * STIFF - part.vr * DAMP) * dt;
      part.vs += ((ts - part.s) * STIFF - part.vs * DAMP) * dt;
      part.x += part.vx * dt;
      part.y += part.vy * dt;
      part.r += part.vr * dt;
      part.s += part.vs * dt;
      if (part.flying && Math.hypot(part.x, part.y) < 9) land(part);
      const rest =
        Math.abs(part.vx) + Math.abs(part.vy) + Math.abs(part.vr) < 1 &&
        Math.abs(part.vs) < 0.01 &&
        Math.hypot(tx - part.x, ty - part.y) < 0.3;
      if (rest) {
        Object.assign(part, { x: tx, y: ty, r: tr, s: ts, vx: 0, vy: 0, vr: 0, vs: 0 });
      } else busy = true;
    }
    const { y } = goal();
    endSpeed += ((y - end) * STIFF - endSpeed * DAMP) * dt;
    end += endSpeed * dt;
    if (Math.abs(y - end) < 0.3 && Math.abs(endSpeed) < 1) [end, endSpeed] = [y, 0];
    else busy = true;
    return busy;
  };

  const carry = (dt: number) => {
    const whole = route.getTotalLength();
    packets = packets.filter((packet) => {
      packet.way += dt * 560;
      const gone = packet.tool !== chosen().value;
      if (packet.way < whole && !gone) {
        const { x, y } = route.getPointAtLength(Math.max(0, packet.way));
        packet.shape.setAttribute("x", String(x - 7));
        packet.shape.setAttribute("y", String(y - 7));
        packet.shape.classList.toggle("on", packet.way > 0);
        return true;
      }
      packet.shape.remove();
      if (!gone && parts[packet.part]?.inside) {
        const has = arrived.get(packet.tool) ?? new Set();
        arrived.set(packet.tool, has.add(packet.part));
        fill();
      }
      return false;
    });
  };

  let last = 0;
  const frame = (now: number) => {
    const passed = Math.min(0.032, (now - last) / 1000 || 0.016);
    last = now;
    let busy = false;
    for (let n = 0; n < 4; n++) busy = step(passed / 4) || busy;
    draw();
    carry(passed);
    running = busy || packets.length > 0;
    if (running) requestAnimationFrame(frame);
  };
  function wake() {
    if (calm) {
      for (const part of parts) {
        const to = part.inside ? { x: 0, y: 0, r: 0 } : part.home;
        Object.assign(part, to, { s: 1, flying: false });
      }
      end = goal().y;
      draw();
    } else if (!running) {
      running = true;
      last = performance.now();
      requestAnimationFrame(frame);
    }
  }

  /* What people can do */

  const put = (part: Part, inside: boolean) => {
    if (part.inside === inside) return;
    part.inside = inside;
    part.button.setAttribute("aria-pressed", String(inside));
    part.flying = inside && !calm;
    if (inside && calm) land(part);
    if (!inside) {
      part.button.classList.remove("in");
      arrived.get(chosen().value)?.delete(parts.indexOf(part));
      fill();
    }
    say();
    wake();
  };

  const at = (event: PointerEvent) => {
    const box = root.getBoundingClientRect();
    return { x: event.clientX - box.left, y: event.clientY - box.top };
  };

  parts.forEach((part) => {
    const { button } = part;
    let skip = false;
    button.addEventListener("click", () => {
      if (!skip) {
        active = part;
        put(part, !part.inside);
      }
      skip = false;
    });
    const enter = () => {
      if (held) return;
      active = part;
      wake();
    };
    const leave = () => {
      if (active === part && !held && !part.flying) active = null;
      wake();
    };
    button.addEventListener("focus", enter);
    button.addEventListener("blur", leave);
    if (calm) return;
    button.addEventListener("pointerenter", (event) => event.pointerType !== "touch" && enter());
    button.addEventListener("pointerleave", leave);
    // A finger scrolls the page, so it taps. A mouse or a pen can also carry.
    button.addEventListener("pointerdown", (event) => {
      if (event.pointerType === "touch" || event.button) return;
      const { x, y } = at(event);
      pointer = { x, y };
      held = {
        part,
        dx: x - part.cell.x - part.x,
        dy: y - part.cell.y - part.y,
        moved: false,
      };
      button.setPointerCapture(event.pointerId);
      const start = { x, y };
      const move = (next: PointerEvent) => {
        pointer = at(next);
        if (!held?.moved && Math.hypot(pointer.x - start.x, pointer.y - start.y) > 5 && held) {
          held.moved = true;
          active = part;
          button.classList.add("held");
          button.classList.remove("in");
          part.flying = false;
        }
        wake();
      };
      const drop = () => {
        button.removeEventListener("pointermove", move);
        button.removeEventListener("pointerup", drop);
        button.removeEventListener("pointercancel", drop);
        button.classList.remove("held");
        const moved = held?.moved;
        held = null;
        if (!moved || !pointer) return;
        skip = true;
        setTimeout(() => {
          skip = false;
        });
        const near =
          pointer.x > edge.left - 50 &&
          pointer.x < edge.right + 30 &&
          pointer.y > edge.top - 40 &&
          pointer.y < edge.bottom + 40;
        if (near) {
          part.inside = false;
          put(part, true);
          return;
        }
        // It stays where it was put down, inside the free field.
        const free = place(field);
        const keep = (value: number, low: number, high: number) =>
          Math.max(low, Math.min(high, value));
        const { cell } = part;
        put(part, false);
        part.home.x =
          keep(cell.x + part.x, free.x + cell.w / 2, free.x + free.w - cell.w / 2) - cell.x;
        part.home.y =
          keep(cell.y + part.y, free.y + cell.h / 2, free.y + free.h - cell.h / 2 - 56) - cell.y;
        wake();
      };
      button.addEventListener("pointermove", move);
      button.addEventListener("pointerup", drop);
      button.addEventListener("pointercancel", drop);
      wake();
    });
  });

  if (!calm) {
    root.addEventListener("pointermove", (event) => {
      if (event.pointerType === "touch" || held) return;
      pointer = at(event);
      if (parts.some((part) => !part.inside)) wake();
    });
    root.addEventListener("pointerleave", () => {
      if (!held) pointer = null;
      wake();
    });
  }

  tools.addEventListener("change", () => {
    sendAll();
    say();
    wake();
  });

  const collect = (chosenParts: Part[]) => {
    chosenParts.forEach((part, n) => {
      if (calm) put(part, true);
      else setTimeout(() => put(part, true), n * 110);
    });
  };
  again.addEventListener("click", () => {
    const loose = parts.filter((part) => !part.inside);
    if (loose.length > 3) return collect(loose);
    measure();
    for (const part of parts) {
      put(part, false);
      part.vs += calm ? 0 : 3;
    }
  });

  addEventListener("resize", () => {
    measure();
    if (!running) end = goal().y;
    wake();
    draw();
  });

  /* The start */

  measure();
  end = goal().y;
  again.hidden = false;
  root.classList.add("live");
  if (calm) {
    arrived.set(chosen().value, new Set(parts.keys()));
    say();
    draw();
    return;
  }
  parts.forEach((part) => {
    part.inside = false;
    part.button.classList.remove("in");
    part.button.setAttribute("aria-pressed", "false");
    Object.assign(part, part.home);
  });
  fill();
  say();
  draw();
  // Most parts find their place by themselves. The last ones are left for the visitor.
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry?.isIntersecting) return;
      seen.disconnect();
      setTimeout(
        () => collect(parts.filter((part, n) => !LEFT_FOR_YOU.includes(n) && !part.inside)),
        1100,
      );
    },
    { threshold: 0.4 },
  );
  seen.observe(cells);
  // A typeface that arrives late changes the sizes.
  document.fonts.ready.then(() => {
    measure();
    wake();
  });
}
