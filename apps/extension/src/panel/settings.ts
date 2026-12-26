/** Settings only. Nothing of a pack is ever stored in the browser. */

export const BUDGET = { usual: 4000, least: 100, most: 1_000_000 };

export function isBudget(value: unknown): value is number {
  return Number.isInteger(value) && Number(value) >= BUDGET.least && Number(value) <= BUDGET.most;
}

export async function loadBudget(): Promise<number> {
  const { budget } = await chrome.storage.local.get("budget");
  return isBudget(budget) ? budget : BUDGET.usual;
}

export async function saveBudget(budget: number): Promise<void> {
  await chrome.storage.local.set({ budget });
}
