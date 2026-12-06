import { lazy, Suspense, useMemo } from "react";
import { useTranslation } from "react-i18next";

import type { DonutChartProps } from "@/components/donut-chart";
import type { DashboardOverview } from "@/features/dashboard/schemas";
import { formatDateTimeInline } from "@/utils/formatters";
import type { RemainingItem, SafeLineView } from "@/features/dashboard/utils";

const DonutChart = lazy(() =>
  import("@/components/donut-chart").then((module) => ({
    default: (props: DonutChartProps) => <module.DonutChart {...props} />,
  })),
);

function chartItems(items: RemainingItem[], percent = false) {
  return items.map((item) => ({
    ...item,
    id: item.accountId,
    value: percent ? item.remainingPercent ?? 0 : item.value,
  }));
}

export type UsageDonutsProps = {
	primaryItems: RemainingItem[];
	secondaryItems: RemainingItem[];
	primaryTotal: number;
	secondaryTotal: number;
	primaryCenterValue?: number;
	secondaryCenterValue?: number;
	safeLinePrimary?: SafeLineView | null;
	safeLineSecondary?: SafeLineView | null;
	// Hide the 5 h donut when no account in scope has a 5 h window.
	showPrimary?: boolean;
	showWeekly?: boolean;
	monthly?: DashboardOverview["summary"]["monthlyWindow"];
	monthlyItems?: RemainingItem[];
	shareGridWithPace?: boolean;
};

export function UsageDonuts({
	primaryItems,
	secondaryItems,
	primaryTotal,
	secondaryTotal,
	primaryCenterValue,
	secondaryCenterValue,
	safeLinePrimary,
	safeLineSecondary,
	showPrimary = true,
	showWeekly = true,
	monthly,
	monthlyItems,
	shareGridWithPace = false,
}: UsageDonutsProps) {
	const { t } = useTranslation();
	const primaryChartItems = useMemo(() => chartItems(primaryItems), [primaryItems]);
	const secondaryChartItems = useMemo(() => chartItems(secondaryItems), [secondaryItems]);
	const percent = monthly?.capacityCredits == null;
	const monthlyChartItems = useMemo(() => chartItems(monthlyItems ?? [], percent), [monthlyItems, percent]);
	const count = Number(showPrimary) + Number(showWeekly) + Number(Boolean(monthly));
	const columns = count === 3 ? "lg:grid-cols-3" : count === 2 ? "lg:grid-cols-2" : "";

	return (
		<Suspense fallback={null}>
			<div className={shareGridWithPace ? "contents" : `grid min-w-0 gap-4 ${columns}`}>
				{showPrimary ? (
					<DonutChart
						title={t("dashboard.usage.fiveHourCredits")}
						items={primaryChartItems}
						total={primaryTotal}
						centerValue={primaryCenterValue}
						safeLine={safeLinePrimary}
						centerLayout="credits"
					/>
				) : null}
				{showWeekly ? (
					<DonutChart
						title={t("dashboard.usage.weeklyCredits")}
						items={secondaryChartItems}
						total={secondaryTotal}
						centerValue={secondaryCenterValue}
						safeLine={safeLineSecondary}
						centerLayout="credits"
					/>
				) : null}
				{monthly ? (
					<DonutChart
						title={t(percent ? "dashboard.usage.monthlyQuota" : "dashboard.usage.monthlyCredits")}
						subtitle={monthly.resetAt ? t("accounts.usage.resetsAt", { label: formatDateTimeInline(monthly.resetAt) }) : undefined}
						items={monthlyChartItems}
						total={monthly.capacityCredits ?? monthly.accountCount * 100}
						centerValue={monthly.remainingCredits ?? monthly.remainingPercent}
						centerLayout={percent ? "percent" : "credits"}
					/>
				) : null}
			</div>
		</Suspense>
	);
}
