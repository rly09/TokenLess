// The first page of each document, small. Kept in memory only, like all pictures of pages.

import { h, icon } from "./dom.js";
import { documentById, onChange } from "./store.js";

const WIDTH = 80; // twice what is shown, for sharp screens
const pictures = new Map(); // document -> canvas, or null if there is no picture
const places = new Map(); // document -> the box that waits for its picture
let working = false;

const seen = new IntersectionObserver((entries) => {
  for (const { target, isIntersecting } of entries) target.near = isIntersecting;
  next();
});

export function cover(item) {
  const box = h("span", { class: "cover", "aria-hidden": "true" });
  const known = pictures.get(item.id);
  if (known) box.append(known);
  else {
    box.append(icon("file"));
    if (item.state === "ready" && known === undefined) {
      const old = places.get(item.id);
      if (old) seen.unobserve(old);
      places.set(item.id, box);
      seen.observe(box);
    }
  }
  return box;
}

// One at a time, so that the reader does not have to wait behind a long list.
async function next() {
  if (working) return;
  const [id, box] = [...places].find(([, place]) => place.near && place.isConnected) ?? [];
  if (!id) return;
  working = true;
  const image = new Image();
  image.src = `/api/documents/${id}/pages/1/image?width=400`;
  const canvas = await image.decode().then(() => {
    const node = h("canvas", { width: WIDTH, height: Math.round((WIDTH * image.naturalHeight) / image.naturalWidth) });
    const pen = node.getContext("2d");
    pen.imageSmoothingQuality = "high";
    pen.drawImage(image, 0, 0, node.width, node.height);
    return node;
  }, () => null);
  working = false;
  seen.unobserve(box);
  const place = places.get(id);
  places.delete(id);
  if (documentById(id)) {
    pictures.set(id, canvas);
    if (canvas) place.replaceChildren(canvas);
  }
  next();
}

onChange(() => {
  for (const id of [...pictures.keys(), ...places.keys()]) {
    if (documentById(id)) continue;
    pictures.delete(id);
    places.delete(id);
  }
});
