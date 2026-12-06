import { lazy, Suspense } from "react";
import { Clock, Flame, RotateCcw } from "lucide-react";
import type { TFunction } from "i18next";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { AdditionalQuotaRoutingPolicy, DashboardSettings } from "@/features/settings/schemas";
import { cn } from "@/lib/utils";
import type { AccountTrendChartProps } from "@/features/accounts/components/account-trend-chart";
import type {
  AccountAdditionalQuota,
  AccountSummary,
  AccountTrendsResponse,
  AccountUsageResetCredits,
} from "@/features/accounts/schemas";
import { useDateDisplayFormatStore } from "@/hooks/use-date-format";
import { useSmoothPercent } from "@/hooks/use-smooth-percent";
import { quotaBarColor, quotaBarTrack } from "@/utils/account-status";
import {
  formatCompactNumber,
  formatCurrency,
  formatDateTimeInline,
  formatPercentNullable,
  formatQuotaResetLabel,
  formatResetRelative,
  formatSingleUnitRemaining,
  formatTimeLong,
  formatWindowLabel,
} from "@/utils/formatters";

const AccountTrendChart = lazy(() =>
  import("@/features/accounts/components/account-trend-chart").then((module) => ({
    default: (props: AccountTrendChartProps) => <module.AccountTrendChart {...props} />,
  })),
);

export type AccountUsagePanelProps = {
  account: AccountSummary;
  onRecalibrate?: (accountId: string) => void;
  quotaPolicyEditor?: QuotaPolicyEditor;
  trends?: AccountTrendsResponse | null;
  resetCredits?: AccountUsageResetCredits | null;
  resetCreditsLoading?: boolean;
  resetCreditsUnavailable?: boolean;
  resetDisabled?: boolean;
  recalibrateDisabled?: boolean;
  onReset?: (accountId: string) => void;
};

function QuotaRow({
  label,
  percent,
  resetAt,
}: {
  label: string;
  percent: number | null;
  resetAt: string | null | undefined;
}) {
  const { t } = useTranslation();
  const clamped = percent === null ? 0 : Math.max(0, Math.min(100, percent));
  const hasPercent = percent !== null;
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium">{t("accounts.usage.remainingLabel", { label })}</span>
        <span
          className={cn(
            "tabular-nums font-medium",
            !hasPercent
              ? "text-muted-foreground"
              : clamped >= 70
                ? "text-emerald-600 dark:text-emerald-400"
                : clamped >= 30
                  ? "text-amber-600 dark:text-amber-400"
                  : "text-red-600 dark:text-red-400",
          )}
        >
          {formatPercentNullable(percent, 1)}
        </span>
      </div>
      <div className={cn("h-1.5 w-full overflow-hidden rounded-full", quotaBarTrack(clamped))}>
        <div
          className={cn("h-full rounded-full transition-colors duration-500 ease-out", quotaBarColor(clamped))}
          style={{ width: `${clamped}%` }}
        />
      </div>
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Clock className="h-3 w-3 shrink-0" />
        <span>{t("accounts.usage.resetAt", { label: formatQuotaResetLabel(resetAt ?? null) })}</span>
      </div>
    </div>
  );
}

const ADDITIONAL_LIMIT_LABELS: Record<string, string> = {
  codex_spark: "GPT-5.3-Codex-Spark",
  codex_other: "GPT-5.3-Codex-Spark",
  "gpt-5.3-codex-spark": "GPT-5.3-Codex-Spark",
};

function formatAdditionalLimitName(limitName: string, quotaKey?: string | null): string {
  const normalizedQuotaKey = quotaKey?.trim().toLowerCase();
  if (normalizedQuotaKey && ADDITIONAL_LIMIT_LABELS[normalizedQuotaKey]) {
    return ADDITIONAL_LIMIT_LABELS[normalizedQuotaKey];
  }
  const normalized = limitName.trim().toLowerCase();
  return ADDITIONAL_LIMIT_LABELS[normalized] ?? limitName.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatResetCountdown(resetAt: number | null, t: TFunction): string | null {
  if (resetAt === null) return null;
  const diffMs = resetAt * 1000 - Date.now();
  if (diffMs < -5 * 60_000) return t("accounts.usage.noRecentData");
  if (diffMs <= 0) return t("formatters.resetting");
  return t("accounts.usage.resetsAt", { label: formatResetRelative(diffMs) });
}

function AdditionalQuotaRow({
  label,
  usedPercent,
  resetAt,
}: {
  label: string;
  usedPercent: number;
  resetAt: number | null;
}) {
  const { t } = useTranslation();
  const clamped = Math.max(0, Math.min(100, usedPercent));
  const countdownLabel = formatResetCountdown(resetAt, t);

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="text-muted-foreground">{label}</span>
        <span className="tabular-nums font-medium">{t("accounts.usage.percentUsed", { percent: Math.round(usedPercent) })}</span>
      </div>
      <div className="h-1.5 rounded-full bg-muted">
        <div
          className={cn(
            "h-full rounded-full transition-all",
            clamped > 95
              ? "bg-red-500"
              : clamped > 80
                ? "bg-orange-500"
                : clamped > 60
                  ? "bg-amber-500"
                  : "bg-green-500",
          )}
          style={{ width: `${clamped}%` }}
        />
      </div>
      {countdownLabel ? <p className="text-[11px] text-muted-foreground">{countdownLabel}</p> : null}
    </div>
  );
}

export type QuotaPolicyEditor = {
  policies: DashboardSettings["additionalQuotaPolicies"];
  overrides: DashboardSettings["additionalQuotaRoutingPolicies"];
  busy: boolean;
  save: (quotaKey: string, policy: AdditionalQuotaRoutingPolicy | "default") => void;
};

const policyLabels = {
  burn_first: "common.routingPolicies.burnFirst",
  normal: "common.routingPolicies.normal",
  preserve: "common.routingPolicies.preserve",
  inherit: "common.routingPolicies.inherit",
} as const;

function AdditionalQuotaPolicy({ quota, editor }: { quota: AccountAdditionalQuota; editor?: QuotaPolicyEditor }) {
  const { t } = useTranslation();
  if (quota.state === "not_offered") return null;

  const policy = editor?.policies.find((entry) => entry.quotaKey === quota.quotaKey);
  if (editor && policy) {
    const override = editor.overrides?.[policy.quotaKey];
    return (
      <Select
        value={override ?? "default"}
        disabled={editor.busy}
        onValueChange={(value: AdditionalQuotaRoutingPolicy | "default") => editor.save(policy.quotaKey, value)}
      >
        <SelectTrigger
          size="sm"
          className="max-w-full text-xs"
          aria-label={t("settings.routing.additionalQuota.policyAria", { quotaKey: policy.displayLabel })}
        >
          <SelectValue>
            {override
              ? t(policyLabels[override])
              : t("accounts.usage.defaultPolicy", { policy: t(policyLabels[policy.routingPolicy]) })}
          </SelectValue>
        </SelectTrigger>
        <SelectContent>
          <SelectGroup>
            <SelectLabel>{t("accounts.usage.routingForAllAccounts")}</SelectLabel>
            <SelectItem value="default">{t("accounts.usage.useDefault")}</SelectItem>
            {Object.entries(policyLabels).map(([value, label]) => (
              <SelectItem key={value} value={value}>{t(label)}</SelectItem>
            ))}
          </SelectGroup>
        </SelectContent>
      </Select>
    );
  }

  if (!quota.routingPolicy || quota.routingPolicy === "inherit") return null;
  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-orange-200 bg-orange-50 px-1.5 py-0.5 text-[10px] font-medium text-orange-700 dark:border-orange-900/60 dark:bg-orange-950/40 dark:text-orange-300">
      <Flame className="h-3 w-3" aria-hidden="true" />
      {t(policyLabels[quota.routingPolicy])}
    </span>
  );
}

function ResetCreditsRow({
  accountId,
  resetCredits,
  loading,
  unavailable,
  nearestExpiresAt,
  resetDisabled,
  onReset,
}: {
  accountId: string;
  resetCredits?: AccountUsageResetCredits | null;
  loading?: boolean;
  unavailable?: boolean;
  nearestExpiresAt?: string | null;
  resetDisabled?: boolean;
  onReset?: (accountId: string) => void;
}) {
  const { t } = useTranslation();
  const dateDisplayFormat = useDateDisplayFormatStore((state) => state.dateDisplayFormat);
  if (resetCredits == null && !loading && !unavailable) {
    return null;
  }

  const availableCount = resetCredits?.availableCount ?? 0;
  const valueLabel =
    loading && resetCredits == null
      ? t("accounts.usage.resetCredits.checking")
      : unavailable && resetCredits == null
        ? t("common.states.unavailable")
        : t("accounts.usage.resetCredits.available", { count: availableCount });
  const expiryCountdown = nearestExpiresAt ? formatSingleUnitRemaining(nearestExpiresAt) : null;

  return (
    <div className="flex items-center justify-between gap-3 rounded-md border bg-background/60 px-3 py-2 text-xs">
      <span className="flex min-w-0 items-center gap-2 text-muted-foreground">
        <RotateCcw className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span className="truncate font-medium">{t("accounts.usage.resetCredits.title")}</span>
      </span>
      <span className="flex min-w-0 flex-1 items-center justify-end gap-2">
        {nearestExpiresAt && expiryCountdown ? (
          <span className="min-w-0 max-w-[min(18rem,42vw)] truncate text-[11px] text-muted-foreground">
            {t("accounts.usage.resetCredits.expires", {
              time: formatDateTimeInline(nearestExpiresAt, dateDisplayFormat),
            })}{" "}
            <span className="tabular-nums">({expiryCountdown.label})</span>
          </span>
        ) : null}
        <span className="shrink-0 tabular-nums font-semibold">{valueLabel}</span>
        {onReset ? (
          <Button
            type="button"
            size="sm"
            variant="ghost"
            className="h-6 shrink-0 gap-1 px-1.5 text-[11px]"
            aria-label={t("accounts.usageResetDialog.title")}
            onClick={() => onReset(accountId)}
            disabled={resetDisabled || availableCount <= 0}
          >
            <RotateCcw className="h-3 w-3" aria-hidden="true" />
            {t("common.actions.reset")}
          </Button>
        ) : null}
      </span>
    </div>
  );
}

/** Remount display state when switching to a different account. */
export function AccountUsagePanel(props: AccountUsagePanelProps) {
  return <AccountUsagePanelContent key={props.account.accountId} {...props} />;
}

/** Present the selected account's usage, quota windows, and trend chart. */
function AccountUsagePanelContent({
  account,
  quotaPolicyEditor,
  onRecalibrate,
  trends,
  resetCredits,
  resetCreditsLoading,
  resetCreditsUnavailable,
  recalibrateDisabled,
  resetDisabled = false,
  onReset,
}: AccountUsagePanelProps) {
  const { t } = useTranslation();
  const dateDisplayFormat = useDateDisplayFormatStore((state) => state.dateDisplayFormat);
  const primaryState = useSmoothPercent(account.usage?.primaryRemainingPercent ?? null);
  const secondaryState = useSmoothPercent(account.usage?.secondaryRemainingPercent ?? null);
  const monthlyState = useSmoothPercent(account.usage?.monthlyRemainingPercent ?? null);
  const primary = primaryState.percent;
  const secondary = secondaryState.percent;
  const monthly = monthlyState.percent;
  const requestUsage = account.requestUsage ?? null;
  const hasRequestUsage = (requestUsage?.requestCount ?? 0) > 0;
  const hasPrimaryWindow = account.windowMinutesPrimary != null || primaryState.everKnown;
  const hasSecondaryWindow = account.windowMinutesSecondary != null || secondaryState.everKnown;
  const hasMonthlyWindow = account.windowMinutesMonthly != null || monthlyState.everKnown;
  const weeklyOnly = !hasPrimaryWindow && hasSecondaryWindow;
  const primaryTrendPoints = trends?.primary ?? [];
  const secondaryTrendPoints = trends?.secondary ?? [];
  const secondaryScheduledTrendPoints = trends?.secondaryScheduled ?? [];
  const monthlyOnly = hasMonthlyWindow && !hasPrimaryWindow && !hasSecondaryWindow;
  const hasTrends =
    primaryTrendPoints.length > 0 || secondaryTrendPoints.length > 0 || secondaryScheduledTrendPoints.length > 0;

  return (
    <div className="min-w-0 space-y-4 rounded-lg border bg-muted/30 p-4">
      <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{t("accounts.usage.title")}</h3>
      <div className={cn("grid gap-4", weeklyOnly || monthlyOnly ? "grid-cols-1" : "grid-cols-1 sm:grid-cols-2")}>
        {monthlyOnly ? (
          <QuotaRow label={t("common.quota.monthly")} percent={monthly} resetAt={account.resetAtMonthly} />
        ) : (
          <>
            {!weeklyOnly && <QuotaRow label="5h" percent={primary} resetAt={account.resetAtPrimary} />}
            <QuotaRow label={t("common.quota.weekly")} percent={secondary} resetAt={account.resetAtSecondary} />
          </>
        )}
      </div>
      {account.effectiveWeeklyCapacitySource && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border bg-background/60 px-3 py-2 text-xs">
          <div className="space-y-1">
            <p className="font-medium">{t("accounts.calibration.title")}</p>
            <p className="tabular-nums">
              {account.calibratedWeeklyCapacityCredits == null
                ? t("accounts.calibration.noEstimate")
                : t("accounts.calibration.measurement", { credits: account.calibratedWeeklyCapacityCredits.toLocaleString(undefined, { maximumFractionDigits: 0 }) })}
            </p>
            <p className="text-muted-foreground">
              {t("accounts.calibration.evidence", {
                count: account.calibratedWeeklyWindowCount ?? 0,
                confidence: t(`accounts.calibration.confidence.${account.calibratedWeeklyConfidence ?? "none"}`),
                source: t(`accounts.calibration.source.${account.effectiveWeeklyCapacitySource}`),
              })}
            </p>
          </div>
          {onRecalibrate && (
            <Button size="sm" variant="outline" disabled={recalibrateDisabled} onClick={() => onRecalibrate(account.accountId)}>
              {t("accounts.calibration.recalibrate")}
            </Button>
          )}
        </div>
      )}
      <ResetCreditsRow
        accountId={account.accountId}
        resetCredits={resetCredits}
        loading={resetCreditsLoading}
        unavailable={resetCreditsUnavailable}
        nearestExpiresAt={account.resetCreditNearestExpiresAt ?? null}
        resetDisabled={resetDisabled}
        onReset={onReset}
      />
      <div className="rounded-md border bg-background/60 px-3 py-2">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">{t("accounts.usage.requestLogsTotal")}</p>
        {hasRequestUsage ? (
          <p className="mt-1 break-words text-xs tabular-nums text-muted-foreground">
            {t("accounts.usage.requestUsageMeta", {
              tokens: formatCompactNumber(requestUsage?.totalTokens),
              cached: formatCompactNumber(requestUsage?.cachedInputTokens),
              requests: formatCompactNumber(requestUsage?.requestCount),
              cost: formatCurrency(requestUsage?.totalCostUsd),
            })}
          </p>
        ) : (
          <p className="mt-1 text-xs text-muted-foreground">{t("accounts.usage.noRequestUsage")}</p>
        )}
      </div>
      {account.additionalQuotas.length > 0 ? (
        <div className="space-y-3">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            {t("accounts.usage.additionalQuotas")}
          </p>
          {account.additionalQuotas.map((quota) => (
            <div key={quota.quotaKey ?? quota.limitName} className="rounded-md border bg-background/60 px-3 py-2 space-y-2">
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs font-medium">
                <span>{quota.displayLabel ?? formatAdditionalLimitName(quota.limitName, quota.quotaKey)}</span>
                <AdditionalQuotaPolicy quota={quota} editor={quotaPolicyEditor} />
              </div>
              {quota.state === "standby" ? (
                <p className="text-xs text-muted-foreground">{t("accounts.usage.reserveStandby")}</p>
              ) : quota.state === "not_offered" ? (
                <p className="text-xs text-muted-foreground">
                  {t("accounts.usage.reserveNotOffered", { date: formatTimeLong(quota.lastRecordedAt, dateDisplayFormat).date })}
                </p>
              ) : (
                <>
                  {quota.primaryWindow != null ? (
                    <AdditionalQuotaRow
                      label={formatWindowLabel("primary", quota.primaryWindow.windowMinutes ?? null)}
                      usedPercent={quota.primaryWindow.usedPercent}
                      resetAt={quota.primaryWindow.resetAt ?? null}
                    />
                  ) : null}
                  {quota.secondaryWindow != null ? (
                    <AdditionalQuotaRow
                      label={formatWindowLabel("secondary", quota.secondaryWindow.windowMinutes ?? null)}
                      usedPercent={quota.secondaryWindow.usedPercent}
                      resetAt={quota.secondaryWindow.resetAt ?? null}
                    />
                  ) : null}
                </>
              )}
            </div>
          ))}
        </div>
      ) : null}
      {hasTrends && (
        <div className="pt-3">
          <div className="mb-2 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{t("accounts.usage.trendTitle")}</h4>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px] text-muted-foreground">
              {primaryTrendPoints.length > 0 && (
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-2 w-2 rounded-full bg-chart-1" />
                  5h
                </span>
              )}
              {secondaryTrendPoints.length > 0 && (
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-2 w-2 rounded-full bg-chart-2" />
                  {monthlyOnly ? t("common.quota.monthly") : t("common.quota.weekly")}
                </span>
              )}
              {secondaryScheduledTrendPoints.length > 0 ? (
                <span className="flex items-center gap-1.5">
                  <span className="inline-block h-0 w-4 border-t border-dashed border-chart-2" />
                  {monthlyOnly ? t("accounts.usage.monthlyPlan") : t("accounts.usage.weeklyPlan")}
                </span>
              ) : null}
            </div>
          </div>
          <Suspense fallback={<div className="h-[220px]" />}>
            <AccountTrendChart
              monthly={monthlyOnly}
              primary={primaryTrendPoints}
              secondary={secondaryTrendPoints}
              secondaryScheduled={secondaryScheduledTrendPoints}
            />
          </Suspense>
        </div>
      )}
    </div>
  );
}
