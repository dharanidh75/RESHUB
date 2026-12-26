export const deviceZone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
export function localInput(date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}
export function tomorrow() {
  const date = new Date();
  date.setDate(date.getDate() + 1);
  date.setHours(9, 0, 0, 0);
  return localInput(date);
}
export function move(date, days) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
}
export function range(date, mode) {
  const day = move(date, 0);
  if (mode === "Day") return [day, move(day, 1)];
  const first = mode === "Month" ? new Date(day.getFullYear(), day.getMonth(), 1) : day;
  const start = move(first, -((first.getDay() + 6) % 7));
  return [start, move(start, mode === "Month" ? 42 : 7)];
}
export function dayRows(rows, date) {
  const start = move(date, 0), end = move(start, 1);
  return rows.filter(row => row.start
    ? new Date(row.start) < end && new Date(row.end) > start
    : new Date(row.end) >= start && new Date(row.end) < end);
}
