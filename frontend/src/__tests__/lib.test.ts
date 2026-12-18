import assert from "node:assert/strict";
import test from "node:test";
import {
  formatCurrency,
  formatHumanStatus,
  formatQuantity,
  humanizeSnakeCase,
} from "../lib/format.ts";
import { hasPermission } from "../lib/rbac.ts";

test("formatCurrency formats IDR and USD consistently", () => {
  assert.equal(formatCurrency("500000.00"), "Rp500.000");
  assert.equal(formatCurrency(null), "—");
  assert.match(formatCurrency(125.5, "USD"), /125\.5/);
});

test("formatQuantity trims trailing zeroes cleanly", () => {
  assert.equal(formatQuantity("5.0000"), "5");
  assert.equal(formatQuantity("2.5000"), "2.5");
  assert.equal(formatQuantity(undefined), "—");
});

test("humanizeSnakeCase converts workflow states and actions", () => {
  assert.equal(humanizeSnakeCase("waiting_for_customer"), "Waiting For Customer");
  assert.equal(humanizeSnakeCase("quotation.generated"), "Quotation · Generated");
});

test("formatHumanStatus maps technical enums to friendly Indonesian labels", () => {
  assert.equal(formatHumanStatus("waiting_for_customer"), "Menunggu Balasan Pelanggan");
  assert.equal(formatHumanStatus("human_takeover"), "Ditangani Admin");
  assert.equal(formatHumanStatus("requires_human_review"), "Perlu Verifikasi Toko");
  assert.equal(formatHumanStatus("completed"), "Selesai");
  assert.equal(formatHumanStatus("available"), "Tersedia");
  assert.equal(formatHumanStatus("out_of_stock"), "Stok Habis");
  assert.equal(formatHumanStatus("stale"), "Data Usang");
  assert.equal(formatHumanStatus("unrecorded"), "Belum Tercatat");
});

test("hasPermission enforces PRD Section 3 RBAC matrix", () => {
  assert.equal(hasPermission("owner", "manage_integrations"), true);
  assert.equal(hasPermission("owner", "approve_restricted_actions"), true);

  assert.equal(hasPermission("manager", "approve_restricted_actions"), true);
  assert.equal(hasPermission("manager", "manage_products"), true);
  assert.equal(hasPermission("manager", "manage_integrations"), false);

  assert.equal(hasPermission("staff", "view_orders"), true);
  assert.equal(hasPermission("staff", "edit_order_draft"), true);
  assert.equal(hasPermission("staff", "approve_restricted_actions"), false);
  assert.equal(hasPermission("staff", "manage_customers"), false);
  assert.equal(hasPermission(null, "view_dashboard"), false);
});
