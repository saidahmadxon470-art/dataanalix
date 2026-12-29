import { describe, expect, it } from "vitest";

import { fileFormat, fileProblem, MAX_CSV_BYTES } from "@/lib/upload";

describe("checks before sending a file", () => {
  it("knows the accepted formats by their ending", () => {
    expect(fileFormat("sales.csv")).toBe("csv");
    expect(fileFormat("Hisobot 2026.XLSX")).toBe("xlsx");
    for (const name of ["a.xls", "a.xlsm", "a.csv.exe", "csv", "a.txt", "a."]) {
      expect(fileFormat(name), name).toBeUndefined();
    }
  });

  it("refuses wrong, empty and oversized files, and lets the rest through", () => {
    expect(fileProblem({ name: "a.pdf", size: 10 }, 100)).toBe("unsupportedType");
    expect(fileProblem({ name: "a.csv", size: 0 }, 100)).toBe("emptyFile");
    expect(fileProblem({ name: "a.xlsx", size: 101 }, 100)).toBe("fileTooLarge");
    // A CSV file goes compressed, so it may be larger than what the storage takes.
    expect(fileProblem({ name: "a.csv", size: 101 }, 100)).toBeNull();
    expect(fileProblem({ name: "a.csv", size: MAX_CSV_BYTES + 1 }, 100)).toBe("fileTooLarge");
    expect(fileProblem({ name: "a.csv", size: 100 }, 100)).toBeNull();
  });
});
