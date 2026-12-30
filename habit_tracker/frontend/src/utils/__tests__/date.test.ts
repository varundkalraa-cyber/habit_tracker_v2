import { afterEach, describe, expect, it, vi } from "vitest";
import { formatLocalDate, getLocalTimeZone, isValidIsoDate, shiftLocalDate } from "../date";

describe("local date utilities", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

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

  it("reads the browser IANA timezone and returns null if unavailable", () => {
    const resolvedSpy = vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions");
    resolvedSpy.mockReturnValueOnce({ timeZone: "Asia/Kolkata" } as Intl.ResolvedDateTimeFormatOptions);
    expect(getLocalTimeZone()).toBe("Asia/Kolkata");

    resolvedSpy.mockReturnValueOnce({ timeZone: "   " } as Intl.ResolvedDateTimeFormatOptions);
    expect(getLocalTimeZone()).toBeNull();

    resolvedSpy.mockImplementationOnce(() => {
      throw new Error("Intl unavailable");
    });
    expect(getLocalTimeZone()).toBeNull();
  });
});
