"use server";

import { randomUUID } from "node:crypto";
import { ReviewStatus, TriageUpdate } from "@earnpilot/openapi-client";
import { revalidatePath } from "next/cache";
import { createApiClient } from "./api";
import { requireAdmin } from "./auth";
import { requireSameOrigin } from "./csrf";

function text(form: FormData, key: string) {
  return String(form.get(key) ?? "").trim();
}

function list(form: FormData, key: string) {
  return text(form, key)
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

export async function updateTriage(form: FormData) {
  await requireSameOrigin();
  const admin = await requireAdmin();
  const opportunityId = text(form, "opportunity_id");
  const requestedStatus = text(form, "status") as keyof typeof TriageUpdate.status;
  const status = TriageUpdate.status[requestedStatus];
  if (!status) throw new Error("Invalid triage status");
  await createApiClient(randomUUID(), admin.githubUserId).dashboard.updateOpportunityTriage({
    opportunityId,
    idempotencyKey: randomUUID(),
    requestBody: {
      status,
      expected_version: Number(text(form, "expected_version")),
      reason: text(form, "reason") || null,
    },
  });
  revalidatePath("/overview");
  revalidatePath("/opportunities");
  revalidatePath(`/opportunities/${opportunityId}`);
}

export async function updateSettings(form: FormData) {
  await requireSameOrigin();
  const admin = await requireAdmin();
  await createApiClient(randomUUID(), admin.githubUserId).dashboard.updateDashboardSettings({
    requestBody: {
      expected_version: Number(text(form, "expected_version")),
      skills: list(form, "skills"),
      excluded_stacks: list(form, "excluded_stacks"),
      available_platforms: list(form, "available_platforms"),
      available_payout_methods: list(form, "available_payout_methods"),
      contribution_capabilities: list(form, "contribution_capabilities"),
      minimum_verified_payout: text(form, "minimum_verified_payout"),
      payout_currency: text(form, "payout_currency").toUpperCase(),
      maximum_maintainer_inactivity_days: Number(text(form, "maximum_maintainer_inactivity_days")),
      per_call_usd: text(form, "per_call_usd"),
      per_opportunity_usd: text(form, "per_opportunity_usd"),
      daily_usd: text(form, "daily_usd"),
      monthly_usd: text(form, "monthly_usd"),
      max_retries_per_provider: Number(text(form, "max_retries_per_provider")),
      gemini_enabled: form.get("gemini_enabled") === "on",
      groq_enabled: form.get("groq_enabled") === "on",
    },
  });
  revalidatePath("/settings");
}

export async function decideApproval(form: FormData) {
  await requireSameOrigin();
  const admin = await requireAdmin();
  const approvalId = text(form, "approval_id");
  const decision = text(form, "decision");
  if (!approvalId || !["approve", "reject"].includes(decision)) {
    throw new Error("Invalid approval decision");
  }
  if (decision === "approve" && form.get("final_confirmation") !== "confirmed") {
    throw new Error("Final confirmation is required");
  }
  await createApiClient(
    randomUUID(),
    admin.githubUserId,
  ).approvals.finalDecisionApiV1ApprovalsApprovalIdDecisionPost({
    approvalId,
    idempotencyKey: randomUUID(),
    requestBody: {
      approve: decision === "approve",
      reason: text(form, "reason") || null,
    },
  });
  revalidatePath(`/approval/${approvalId}`);
  revalidatePath("/opportunities");
}

function reviewStatus(value: string): ReviewStatus {
  const status = Object.values(ReviewStatus).find((candidate) => candidate === value);
  if (!status) throw new Error("Invalid compliance review status");
  return status;
}

export async function updateFinancePolicy(form: FormData) {
  await requireSameOrigin();
  const admin = await requireAdmin();
  const configuration = JSON.parse(text(form, "reminder_configuration")) as Record<string, number>;
  await createApiClient(randomUUID(), admin.githubUserId).finance.updateFinancePolicy({
    requestBody: {
      expected_version: Number(text(form, "expected_version")),
      tax_provision_percent: text(form, "tax_provision_percent") || null,
      monthly_allocated_infra_inr: text(form, "monthly_allocated_infra_inr"),
      reminder_configuration: configuration,
      advice_status: reviewStatus(text(form, "advice_status")),
      advice_reference: text(form, "advice_reference") || null,
    },
  });
  revalidatePath("/finance");
}

export async function updateComplianceReminder(form: FormData) {
  await requireSameOrigin();
  const admin = await requireAdmin();
  await createApiClient(randomUUID(), admin.githubUserId).finance.updateComplianceReminder({
    reminderId: text(form, "reminder_id"),
    requestBody: {
      expected_version: Number(text(form, "expected_version")),
      review_status: reviewStatus(text(form, "review_status")),
      advice_reference: text(form, "advice_reference") || null,
      notes: text(form, "notes") || null,
    },
  });
  revalidatePath("/finance");
}
