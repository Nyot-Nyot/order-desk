import assert from "node:assert/strict";
import test from "node:test";
import { ACCESS_TOKEN_KEY, REFRESH_TOKEN_KEY, api } from "../lib/api.ts";

interface StoredSession {
  items: Array<Record<string, unknown>>;
  meta: { total: number; limit: number; offset: number };
}

function installBrowserStub(): Map<string, string> {
  const store = new Map<string, string>();
  const fakeWindow = {
    localStorage: {
      getItem: (key: string) => store.get(key) ?? null,
      setItem: (key: string, value: string) => {
        store.set(key, value);
      },
      removeItem: (key: string) => {
        store.delete(key);
      },
    },
    dispatchEvent: () => true,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  };
  (globalThis as unknown as { window: unknown }).window = fakeWindow;
  return store;
}

function jsonResponse(status: number, payload: unknown): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const USER = {
  id: "user-1",
  email: "owner@orderdesk.test",
  full_name: "Owner",
  role: "owner",
  is_active: true,
};

test("expired access token triggers refresh rotation and replays the request", async () => {
  const store = installBrowserStub();
  store.set(ACCESS_TOKEN_KEY, "old-access");
  store.set(REFRESH_TOKEN_KEY, "old-refresh");

  const calls: Array<{ url: string; authorization: string | undefined }> = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const headers = (init?.headers ?? {}) as Record<string, string>;
    calls.push({ url, authorization: headers.Authorization });
    if (url.endsWith("/auth/refresh")) {
      return jsonResponse(200, {
        success: true,
        data: {
          access_token: "new-access",
          refresh_token: "new-refresh",
          token_type: "bearer",
          expires_in: 3600,
          user: USER,
        },
      });
    }
    if (calls.length === 1) {
      return jsonResponse(401, {
        success: false,
        data: null,
        error: { code: "TOKEN_EXPIRED", message: "Access token expired" },
      });
    }
    const payload: StoredSession = { items: [], meta: { total: 0, limit: 50, offset: 0 } };
    return jsonResponse(200, { success: true, data: payload });
  }) as typeof fetch;

  try {
    const result = await api.listOrders("old-access");
    assert.deepEqual(result.items, []);
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(calls.length, 3);
  assert.equal(calls[0]?.authorization, "Bearer old-access");
  assert.ok(calls[1]?.url.endsWith("/auth/refresh"));
  assert.equal(calls[2]?.authorization, "Bearer new-access");
  assert.equal(store.get(ACCESS_TOKEN_KEY), "new-access");
  assert.equal(store.get(REFRESH_TOKEN_KEY), "new-refresh");
});

test("register posts owner credentials and returns a login session", async () => {
  installBrowserStub();
  const calls: Array<{ url: string; body: unknown }> = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    calls.push({ url, body: JSON.parse(String(init?.body ?? "{}")) });
    return jsonResponse(200, {
      success: true,
      data: {
        access_token: "owner-access",
        refresh_token: "owner-refresh",
        token_type: "bearer",
        expires_in: 3600,
        user: { ...USER, email: "toko.baru@orderdesk.test", full_name: "Toko Baru" },
      },
    });
  }) as typeof fetch;

  try {
    const session = await api.register({
      email: "toko.baru@orderdesk.test",
      password: "rahasia123",
      full_name: "Toko Baru",
      tenant_name: "Toko Berkah Jaya",
    });
    assert.equal(session.user.role, "owner");
    assert.equal(session.access_token, "owner-access");
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(calls.length, 1);
  assert.ok(calls[0]?.url.endsWith("/auth/register"));
  assert.deepEqual(calls[0]?.body, {
    email: "toko.baru@orderdesk.test",
    password: "rahasia123",
    full_name: "Toko Baru",
    tenant_name: "Toko Berkah Jaya",
  });
});

test("failed refresh clears the stored session and surfaces the original error", async () => {
  const store = installBrowserStub();
  store.set(ACCESS_TOKEN_KEY, "old-access");
  store.set(REFRESH_TOKEN_KEY, "old-refresh");

  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async (input: string | URL) => {
    const url = String(input);
    if (url.endsWith("/auth/refresh")) {
      return jsonResponse(401, {
        success: false,
        data: null,
        error: { code: "INVALID_REFRESH_TOKEN", message: "Refresh token is invalid" },
      });
    }
    return jsonResponse(401, {
      success: false,
      data: null,
      error: { code: "TOKEN_EXPIRED", message: "Access token expired" },
    });
  }) as typeof fetch;

  try {
    await assert.rejects(() => api.listOrders("old-access"), /Access token expired/);
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(store.has(ACCESS_TOKEN_KEY), false);
  assert.equal(store.has(REFRESH_TOKEN_KEY), false);
});

test("inventory endpoints build stock listing and mutation requests", async () => {
  installBrowserStub();
  const calls: Array<{
    url: string;
    method?: string;
    body?: unknown;
    authorization?: string;
  }> = [];
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const headers = (init?.headers ?? {}) as Record<string, string>;
    calls.push({
      url,
      method: init?.method,
      body: init?.body ? JSON.parse(String(init.body)) : undefined,
      authorization: headers.Authorization,
    });
    return jsonResponse(200, {
      success: true,
      data: {
        items: [],
        meta: { total: 0, limit: 200, offset: 0 },
        summary: {
          total_products: 0,
          available_count: 0,
          out_of_stock_count: 0,
          stale_count: 0,
          unrecorded_count: 0,
        },
      },
    });
  }) as typeof fetch;

  try {
    const result = await api.listInventory("owner-access", {
      search: "minyak",
      status: "stale",
      limit: 200,
    });
    assert.equal(result.meta.total, 0);
    await api.getInventoryItem("owner-access", "SKU-1", "GUDANG-B");
    await api.setInventoryStock("owner-access", "SKU-1", {
      available_quantity: 12,
      unit: "botol",
    });
    await api.adjustInventoryStock("owner-access", "SKU-1", {
      delta: -2,
      unit: "botol",
      warehouse_id: "MAIN",
    });
  } finally {
    globalThis.fetch = originalFetch;
  }

  assert.equal(calls.length, 4);
  assert.ok(calls[0]?.url.includes("/inventory?"));
  assert.ok(calls[0]?.url.includes("search=minyak"));
  assert.ok(calls[0]?.url.includes("status=stale"));
  assert.ok(calls[0]?.url.includes("limit=200"));
  assert.equal(calls[0]?.authorization, "Bearer owner-access");

  assert.ok(calls[1]?.url.endsWith("/inventory/SKU-1?warehouse_id=GUDANG-B"));

  assert.equal(calls[2]?.method, "PUT");
  assert.ok(calls[2]?.url.endsWith("/inventory/SKU-1"));
  assert.deepEqual(calls[2]?.body, { available_quantity: 12, unit: "botol" });

  assert.equal(calls[3]?.method, "POST");
  assert.ok(calls[3]?.url.endsWith("/inventory/SKU-1/adjust"));
  assert.deepEqual(calls[3]?.body, {
    delta: -2,
    unit: "botol",
    warehouse_id: "MAIN",
  });
});
