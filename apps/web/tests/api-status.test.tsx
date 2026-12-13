import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ApiStatus } from "@/components/api-status";

afterEach(cleanup);

describe("ApiStatus", () => {
  it("shows the version when the API is online", () => {
    render(<ApiStatus health={{ reachable: true, version: "0.1.0" }} />);

    expect(screen.getByRole("status").textContent).toContain("API online (version 0.1.0)");
  });

  it("shows the reason when the API is offline", () => {
    render(<ApiStatus health={{ reachable: false, reason: "API could not be reached" }} />);

    expect(screen.getByRole("status").textContent).toContain("API offline");
  });
});
