/** The connection to the installed TokenLess: a process that the browser starts for this extension
 *  only, and ends with the panel. No port, no address, no network (docs/BROWSER_EXTENSION.md). */

import {
  type ContextService,
  type Matches,
  type Opened,
  type PackSummary,
  type PackView,
  type Prepared,
  type Selection,
  ServiceError,
} from "./service.ts";

export const HOST = "com.tokenless.browser_host";
export const PROTOCOL = 1;
const WAIT = 20_000; // milliseconds
const MAX_QUESTION = 1000;

/** The part of `chrome.runtime.Port` that is used here. */
export interface Port {
  postMessage(message: unknown): void;
  disconnect(): void;
  onMessage: { addListener(listener: (message: unknown) => void): void };
  onDisconnect: { addListener(listener: () => void): void };
}

interface Waiting {
  parts: string[];
  resolve(result: unknown): void;
  reject(error: Error): void;
  timer: ReturnType<typeof setTimeout>;
}

interface Answer {
  id: number | null;
  result?: unknown;
  error?: { code: string; message: string };
  part?: number;
  parts?: number;
  text?: string;
}

interface Hello {
  protocol: number;
  version: string;
  max_file_bytes: number;
}

export class HostService implements ContextService {
  readonly #connect: () => Port;
  readonly #reason: () => string;
  readonly #wait: number;
  readonly #waiting = new Map<number, Waiting>();
  #port: Port | null = null;
  #hello: Promise<Hello> | null = null;
  #last = 0;

  /** `reason` tells why the browser closed the port. */
  constructor(connect: () => Port, reason: () => string, wait = WAIT) {
    this.#connect = connect;
    this.#reason = reason;
    this.#wait = wait;
  }

  async packs(): Promise<PackSummary[]> {
    return (await this.#ask<{ packs: PackSummary[] }>("pack.list")).packs;
  }

  async openFile(file: File): Promise<Opened> {
    const { max_file_bytes } = await this.#ready();
    if (file.size > max_file_bytes) {
      throw new ServiceError("PACK_TOO_LARGE", "The file is too large for a pack.");
    }
    let text: string;
    try {
      const bytes = await file.arrayBuffer();
      text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    } catch {
      throw new ServiceError("PACK_INVALID", "The file could not be read, or is not UTF-8 text.");
    }
    return this.#ask<Opened>("pack.open", { text });
  }

  get(pack: string): Promise<PackView> {
    return this.#ask<PackView>("pack.get", { pack });
  }

  find(question: string): Promise<Matches> {
    return this.#ask<Matches>("pack.find", { question: question.slice(0, MAX_QUESTION) });
  }

  prepare(selection: Selection, withText: boolean): Promise<Prepared> {
    return this.#ask<Prepared>("pack.render", { ...selection, with_text: withText });
  }

  async #ask<Result>(method: string, params: object = {}): Promise<Result> {
    await this.#ready();
    return this.#send<Result>(method, params);
  }

  /** Starts the host if there is none, and asks for its version once. */
  #ready(): Promise<Hello> {
    this.#hello ??= this.#start().catch((error) => {
      this.#close(error);
      throw error;
    });
    return this.#hello;
  }

  async #start(): Promise<Hello> {
    const port = this.#connect();
    this.#port = port;
    port.onMessage.addListener((message) => {
      if (this.#port === port) this.#receive(message as Answer);
    });
    port.onDisconnect.addListener(() => {
      const reason = this.#reason();
      if (this.#port === port) this.#close(disconnected(reason));
    });
    const hello = await this.#send<Hello>("hello", {});
    if (hello.protocol !== PROTOCOL) {
      throw new ServiceError("PROTOCOL_MISMATCH", "Update the extension and TokenLess.");
    }
    return hello;
  }

  #send<Result>(method: string, params: object): Promise<Result> {
    const id = ++this.#last;
    return new Promise<Result>((resolve, reject) => {
      const timer = setTimeout(
        () => this.#close(broken("TokenLess did not answer in time.")),
        this.#wait,
      );
      this.#waiting.set(id, { parts: [], resolve: resolve as Waiting["resolve"], reject, timer });
      try {
        if (!this.#port) throw broken("The connection to TokenLess was closed.");
        this.#port.postMessage({ v: PROTOCOL, id, method, params });
      } catch (error) {
        clearTimeout(timer);
        this.#waiting.delete(id);
        reject(error instanceof ServiceError ? error : broken("TokenLess could not be reached."));
      }
    });
  }

  #receive(answer: Answer): void {
    const waiting = this.#waiting.get(answer.id ?? 0);
    if (!waiting) return;
    let complete = answer;
    if (answer.parts !== undefined) {
      waiting.parts.push(answer.text ?? "");
      if (waiting.parts.length < answer.parts) return;
      complete = JSON.parse(waiting.parts.join("")) as Answer;
    }
    clearTimeout(waiting.timer);
    this.#waiting.delete(answer.id ?? 0);
    const { error } = complete;
    if (error) waiting.reject(new ServiceError(error.code, error.message));
    else waiting.resolve(complete.result);
  }

  /** The next request starts a new host. */
  #close(error: Error): void {
    const port = this.#port;
    this.#port = null;
    this.#hello = null;
    port?.disconnect();
    const waiting = [...this.#waiting.values()];
    this.#waiting.clear();
    for (const one of waiting) {
      clearTimeout(one.timer);
      one.reject(error);
    }
  }
}

const broken = (message: string) => new ServiceError("CONNECTION", message);

/** The browser gives its reason as an English sentence only. An unknown one gets a general answer. */
function disconnected(reason: string): ServiceError {
  if (reason.includes("not found")) {
    return new ServiceError("NOT_INSTALLED", "TokenLess is not connected to this browser.");
  }
  if (reason.includes("forbidden")) {
    return broken("The connection was made for another version of this extension.");
  }
  return broken("TokenLess stopped, or could not be started.");
}

export function installedTokenLess(): HostService {
  return new HostService(
    () => chrome.runtime.connectNative(HOST),
    () => chrome.runtime.lastError?.message ?? "",
  );
}
