/** Rules for the browser-local "new since review" marker. */

export const RECENT_TRANSACTION_REVIEW_KEY =
  "dashboard.recent-transactions.reviewed.v1";

export function readReviewedIds(storage, key = RECENT_TRANSACTION_REVIEW_KEY) {
  try {
    const parsed = JSON.parse(storage?.getItem(key) || "[]");
    return new Set(Array.isArray(parsed) ? parsed.map(String) : []);
  } catch {
    return new Set();
  }
}

export function writeReviewedIds(
  storage,
  ids,
  key = RECENT_TRANSACTION_REVIEW_KEY,
) {
  storage?.setItem(key, JSON.stringify([...ids].map(String).sort()));
}

export function markReviewed(reviewedIds, expenseId) {
  const next = new Set(reviewedIds);
  if (expenseId != null && String(expenseId)) next.add(String(expenseId));
  return next;
}
