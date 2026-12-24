// What the service last reported, shared by all views.

import { api } from "./api.js";
import { toast } from "./dom.js";

const listeners = new Set();
let timer = 0;
let last = "";

export const state = { documents: [], collections: [], preferences: { theme: "system" }, semantic_problem: null, model: null };

export const onChange = (listener) => { listeners.add(listener); return () => listeners.delete(listener); };
export const documentById = (id) => state.documents.find((item) => item.id === id);

const isBusy = (item) => item.state === "queued" || item.state === "indexing"
  || (item.state === "ready" && !item.semantic && !state.semantic_problem && item.activity?.stage !== "embedding_failed");

export async function refresh() {
  clearTimeout(timer);
  const reply = await api.get("/api/state");
  const text = JSON.stringify(reply);
  if (text !== last) {
    last = text;
    Object.assign(state, reply);
    for (const listener of [...listeners]) listener();
  }
  if (state.documents.some(isBusy)) timer = setTimeout(() => refresh().catch(() => {}), 900);
}

// Run a change, show its error if there is one, and load the new state.
export async function act(work) {
  try {
    const result = await work();
    await refresh();
    return result ?? true;
  } catch (error) {
    toast(error.message);
    await refresh().catch(() => {});
    return null;
  }
}
