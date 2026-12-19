import { afterEach, describe, expect, it, vi } from "vitest";
import { apiRequest, ApiError } from "../api/client";

afterEach(() => vi.unstubAllGlobals());

describe("API client", () => {
  it("attaches session credentials and CSRF to mutations", async () => {
    const fetch = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: "test-token" })))
      .mockResolvedValueOnce(new Response(JSON.stringify({ saved: true }), {
        headers: { "Content-Type": "application/json" },
      }));
    vi.stubGlobal("fetch", fetch);
    expect(await apiRequest("/api/auth/preferences", { method: "PATCH", body: { external_ai_consent: false } })).toEqual({ saved: true });
    expect(fetch).toHaveBeenLastCalledWith("/api/auth/preferences", expect.objectContaining({
      credentials: "include", method: "PATCH",
      headers: { "X-CSRFToken": "test-token", "Content-Type": "application/json" },
      body: JSON.stringify({ external_ai_consent: false }),
    }));
  });
  it("retains server errors and status codes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: "Forbidden" }), {
      status: 403, headers: { "Content-Type": "application/json" },
    })));
    const request = apiRequest("/api/private");
    await expect(request).rejects.toMatchObject({ message: "Forbidden", status: 403 });
    await expect(request).rejects.toBeInstanceOf(ApiError);
  });
});
