// The connection, with a stand-in for the port. The real host is used in browser.ts.
import assert from "node:assert/strict";
import { test } from "node:test";
import { HostService, type Port } from "../src/host.ts";

type Request = { id: number; method: string; params: Record<string, unknown> };
type Reply = (request: Request, send: (answer: unknown) => void, end: () => void) => void;

const HELLO = { protocol: 1, version: "0.1.0", max_file_bytes: 50 };

/** A host that answers "hello", and everything else as the test says. */
function host(reply: Reply, { hello = HELLO as object, reason = "", wait = 1000 } = {}) {
  const requests: Request[] = [];
  let starts = 0;
  let ends = 0;
  const service = new HostService(
    () => {
      starts++;
      const listeners: ((message: unknown) => void)[] = [];
      const closed: (() => void)[] = [];
      const send = (answer: unknown) =>
        queueMicrotask(() => listeners.forEach((l) => void l(answer)));
      const end = () => queueMicrotask(() => closed.forEach((l) => void l()));
      const port: Port = {
        postMessage(message) {
          const request = message as Request;
          requests.push(request);
          if (request.method === "hello") send({ id: request.id, result: hello });
          else reply(request, send, end);
        },
        disconnect: () => void ends++,
        onMessage: { addListener: (listener) => void listeners.push(listener) },
        onDisconnect: { addListener: (listener) => void closed.push(listener) },
      };
      return port;
    },
    () => reason,
    wait,
  );
  return { service, requests, starts: () => starts, ends: () => ends };
}
const code = (expected: string) => (error: Error & { code?: string }) => error.code === expected;

test("one connection is used for all requests", async () => {
  const { service, requests, starts } = host(({ id }, send) => send({ id, result: { packs: [] } }));
  await Promise.all([service.packs(), service.packs()]);
  assert.equal(starts(), 1);
  assert.deepEqual(
    requests.map((request) => request.method),
    ["hello", "pack.list", "pack.list"],
  );
});

test("answers find their request in any order, and strange ones are ignored", async () => {
  const later: (() => void)[] = [];
  const { service } = host(({ id, params }, send) => {
    later.unshift(() => send({ id, result: params.pack }));
    if (later.length === 2) {
      send({ id: 99, result: "x" });
      send({ id: null, error: { code: "BAD_REQUEST", message: "" } });
      for (const one of later) one();
    }
  });
  assert.deepEqual(await Promise.all([service.get("a"), service.get("b")]), ["a", "b"]);
});

test("a divided answer is put together", async () => {
  const { service } = host(({ id }, send) => {
    const text = JSON.stringify({ id, result: { matches: ["ü😀"], more: false } });
    send({ id, part: 0, parts: 2, text: text.slice(0, 9) });
    send({ id, part: 1, parts: 2, text: text.slice(9) });
  });
  assert.deepEqual((await service.find("x")).matches, ["ü😀"]);
});

test("an error of the host keeps its code and the connection", async () => {
  const { service, starts } = host(({ id }, send) =>
    send({ id, error: { code: "PACK_NOT_FOUND", message: "Gone" } }),
  );
  await assert.rejects(service.get("a"), code("PACK_NOT_FOUND"));
  await assert.rejects(service.get("a"), code("PACK_NOT_FOUND"));
  assert.equal(starts(), 1);
});

test("a host that ends fails what is waiting, and the next request starts another", async () => {
  let broken = true;
  const { service, starts } = host(({ id }, send, end) => {
    if (broken) end();
    else send({ id, result: { packs: [] } });
  });
  await Promise.all([
    assert.rejects(service.packs(), code("CONNECTION")),
    assert.rejects(service.packs(), code("CONNECTION")),
  ]);
  broken = false;
  assert.deepEqual(await service.packs(), []);
  assert.equal(starts(), 2);
});

for (const [reason, expected] of [
  ["Specified native messaging host not found.", "NOT_INSTALLED"],
  ["Access to the specified native messaging host is forbidden.", "CONNECTION"],
  ["Native host has exited.", "CONNECTION"],
  ["", "CONNECTION"],
] as const) {
  test(`"${reason}" is ${expected}`, async () => {
    const { service } = host((_request, _send, end) => end(), { reason });
    await assert.rejects(service.packs(), code(expected));
  });
}

test("a host without an answer is stopped", async () => {
  const { service, ends } = host(() => {}, { wait: 20 });
  await assert.rejects(service.packs(), code("CONNECTION"));
  assert.equal(ends(), 1);
});

test("a host of another protocol is refused", async () => {
  const { service } = host(() => {}, { hello: { ...HELLO, protocol: 2 } });
  await assert.rejects(service.packs(), code("PROTOCOL_MISMATCH"));
});

test("a file is checked before it is sent", async () => {
  const { service, requests } = host(({ id }, send) => send({ id, result: { outcome: "added" } }));
  await assert.rejects(service.openFile(new File(["x".repeat(51)], "a")), code("PACK_TOO_LARGE"));
  const wrong = new File([new Uint8Array([255, 254])], "a");
  await assert.rejects(service.openFile(wrong), code("PACK_INVALID"));
  await service.openFile(new File(["\ufeffü"], "a"));
  assert.deepEqual(requests.at(-1)?.params, { text: "ü" });
  assert.equal(requests.length, 2);
});

test("the text is asked for only when it is wanted", async () => {
  const { service, requests } = host(({ id }, send) => send({ id, result: {} }));
  const selection = { pack: "a", revision: 1, entries: [], evidence: [], budget: 5 };
  await service.prepare(selection, false);
  await service.prepare(selection, true);
  assert.deepEqual(
    requests.slice(1).map((request) => request.params),
    [
      { ...selection, with_text: false },
      { ...selection, with_text: true },
    ],
  );
});
