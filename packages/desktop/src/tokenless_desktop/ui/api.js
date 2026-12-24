// All requests go to the local service that served this page.

export class ApiError extends Error {
  constructor(code, message) { super(message); this.code = code; }
}

async function request(method, path, { body, headers, signal } = {}) {
  let response;
  try {
    response = await fetch(path, { method, body, headers, signal });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError("OFFLINE", "TokenLess has stopped. Start it again to continue.");
  }
  const reply = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(reply.error?.code, reply.error?.message || "Something went wrong.");
  return reply;
}

const send = (method) => (path, data = {}, options = {}) =>
  request(method, path, { body: JSON.stringify(data), headers: { "content-type": "application/json" }, ...options });

export const api = {
  get: (path, options) => request("GET", path, options),
  post: send("POST"),
  patch: send("PATCH"),
  delete: send("DELETE"),
  upload: (file, collection) => request("POST", "/api/documents", {
    body: file,
    headers: { "x-file-name": encodeURIComponent(file.name), ...(collection ? { "x-collection": collection } : {}) },
  }),
};
