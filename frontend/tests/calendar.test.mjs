import { dayRows, range, move } from "../src/calendarDates.js";
test("week starts Monday even across years", () => {
  const [start, end] = range(new Date(2027, 0, 1), "Week");
  expect(start.getDay()).toBe(1);
  expect(start.getFullYear()).toBe(2026);
  expect(end).toEqual(move(start, 7));
});
test("adjacent events do not spill over midnight", () => {
  const day = new Date(2027, 0, 1);
  const next = move(day, 1);
  const rows = [
    { start: day.toISOString(), end: next.toISOString() },
    { end: next.toISOString() },
  ];
  expect(dayRows(rows, day)).toEqual([rows[0]]);
  expect(dayRows(rows, next)).toEqual([rows[1]]);
});
