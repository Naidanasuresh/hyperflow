import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import App from "./App.jsx";
import { ApiClientError, createApiClient } from "./services/apiClient.js";

describe("Dwani Windows App foundation", () => {
  it("renders all six supported languages and updates selection", async () => {
    const mockClient = {
      health: vi.fn().mockResolvedValue({ status: "ok" }),
    };
    render(<App apiClient={mockClient} />);

    await waitFor(() => {
      expect(screen.getByTestId("api-status")).toHaveTextContent("connected");
    });

    const sourceSelect = screen.getByLabelText("Source Language");
    expect(sourceSelect.querySelectorAll("option")).toHaveLength(6);

    fireEvent.change(sourceSelect, { target: { value: "hi-IN" } });
    expect(sourceSelect.value).toBe("hi-IN");
  });

  it("displays safe error state when backend is unreachable", async () => {
    const mockClient = {
      health: vi.fn().mockRejectedValue(new ApiClientError("Backend unreachable")),
    };
    render(<App apiClient={mockClient} />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Backend unreachable");
    });
  });

  it("propagates AbortSignal and parses structured API errors", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      json: async () => ({ detail: { code: "INVALID_TOKEN", message: "Token expired" } }),
    });
    const client = createApiClient({ baseUrl: "http://127.0.0.1:8787", fetchImpl: fetchMock });
    const controller = new AbortController();

    await expect(client.getUsage("bad-jwt", controller.signal)).rejects.toMatchObject({
      status: 401,
      code: "INVALID_TOKEN",
      message: "Token expired",
    });
    expect(fetchMock).toHaveBeenCalledWith(
      "http://127.0.0.1:8787/v1/usage",
      expect.objectContaining({ signal: controller.signal })
    );
  });
});
