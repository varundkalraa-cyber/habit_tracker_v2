import { describe, expect, it } from "vitest";
import { formatLocalDate, isValidIsoDate, shiftLocalDate } from "../date";

describe("local date utilities", () => {
  it("formats local dates with zero-padded month and day", () => {
    expect(formatLocalDate(new Date(2026, 2, 5))).toBe("2026-03-05");
    expect(formatLocalDate(new Date(2026, 11, 31))).toBe("2026-12-31");
  });

  it("shifts dates across month and year boundaries", () => {
    expect(shiftLocalDate("2026-03-01", -1)).toBe("2026-02-28");
    expect(shiftLocalDate("2026-12-31", 1)).toBe("2027-01-01");
  });

  it("validates strict YYYY-MM-DD calendar dates", () => {
    expect(isValidIsoDate("2026-03-10")).toBe(true);
    expect(isValidIsoDate("2024-02-29")).toBe(true);
    expect(isValidIsoDate("2026-02-29")).toBe(false);
    expect(isValidIsoDate("2026-13-01")).toBe(false);
    expect(isValidIsoDate("not-a-date")).toBe(false);
    expect(isValidIsoDate("2026-3-5")).toBe(false);
  });
});
