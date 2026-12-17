import { describe, expect, it } from "vitest";
import { formatLocalDate, shiftLocalDate } from "../date";

describe("local date utilities", () => {
  it("formats local dates with zero-padded month and day", () => {
    expect(formatLocalDate(new Date(2026, 2, 5))).toBe("2026-03-05");
    expect(formatLocalDate(new Date(2026, 11, 31))).toBe("2026-12-31");
  });

  it("shifts dates across month and year boundaries", () => {
    expect(shiftLocalDate("2026-03-01", -1)).toBe("2026-02-28");
    expect(shiftLocalDate("2026-12-31", 1)).toBe("2027-01-01");
  });
});
