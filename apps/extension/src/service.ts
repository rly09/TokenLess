/** What the panel asks TokenLess. The rules of packs, the search, the text and the counts are in the
 *  Python package (tokenless_context.browser.requests). The panel only shows them. */

export interface PackSummary {
  /** Names the pack in requests. Opened files start with "file:". */
  pack: string;
  title: string;
  revision: number;
  updated_at: string;
  /** null for an opened file. */
  space: string | null;
}

export interface Item {
  type: "entry" | "evidence";
  id: string;
  /** Goal, requirements and decisions are never left out. */
  required: boolean;
  style: "words" | "code" | "quote";
  text: string;
  reason: string | null;
  path: string | null;
  notes: string[];
}

export interface PackView {
  pack: PackSummary;
  /** What can be handed over, in the order of the text. */
  groups: { title: string; items: Item[] }[];
  superseded: Item[];
}

export interface Match {
  pack: string;
  pack_title: string;
  type: "entry" | "evidence" | "title";
  id: string;
  label: string;
  superseded: boolean;
  /** The place that was found, not the whole text. */
  text: string;
}

export interface Matches {
  matches: Match[];
  more: boolean;
  /** Stored packs that are damaged and were not searched. */
  unreadable: number;
}

export interface Caution {
  type: "entry" | "evidence" | "other";
  id: string;
  detail: string;
}

export interface Prepared {
  status: "ok" | "partial" | "budget_insufficient";
  text: string;
  tokens: number;
  /** For everything that was chosen, or for what is always included if even that does not fit. */
  budget_needed: number;
  tokenizer: string;
  count_type: "estimated" | "exact";
  /** Number of chosen parts that did not fit. */
  left_out: number;
  cautions: Caution[];
}

export interface Opened {
  pack: PackSummary;
  outcome: "added" | "unchanged" | "replaced";
}

export interface Selection {
  pack: string;
  revision: number;
  entries: string[];
  evidence: string[];
  budget: number;
}

export interface ContextService {
  packs(): Promise<PackSummary[]>;
  openFile(file: File): Promise<Opened>;
  get(pack: string): Promise<PackView>;
  find(question: string): Promise<Matches>;
  /** `withText` only for the preview: the text does not leave TokenLess before. */
  prepare(selection: Selection, withText: boolean): Promise<Prepared>;
}

/** `code` is one of the host, or CONNECTION if there is no working host. */
export class ServiceError extends Error {
  readonly code: string;
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}
