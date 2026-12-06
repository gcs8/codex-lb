import { useTranslation } from "react-i18next";

import type { CreditReserves } from "@/features/dashboard/schemas";
import { useDateDisplayFormatStore } from "@/hooks/use-date-format";
import { formatDateTimeInline, formatNumber } from "@/utils/formatters";

export function CreditReserveLines({ reserves }: { reserves: CreditReserves }) {
  const { t } = useTranslation();
  const dateFormat = useDateDisplayFormatStore((state) => state.dateDisplayFormat);
  const { availableResetCredits, nearestResetCreditExpiresAt, purchasedCredits, hasUnlimitedPurchasedCredits } = reserves;
  if (!availableResetCredits && !purchasedCredits && !hasUnlimitedPurchasedCredits) {
    return null;
  }

  return (
    <div className="mt-2 space-y-0.5 border-t pt-2 text-xs text-muted-foreground">
      <p className="font-medium text-foreground">{t("dashboard.reserves.title")}</p>
      {availableResetCredits > 0 && (
        <p>
          {t("dashboard.reserves.reset", { count: availableResetCredits, value: formatNumber(availableResetCredits) })}
          {nearestResetCreditExpiresAt && (
            <> · {t("accounts.usage.resetCredits.expires", { time: formatDateTimeInline(nearestResetCreditExpiresAt, dateFormat) })}</>
          )}
        </p>
      )}
      {purchasedCredits > 0 && (
        <p>{t("dashboard.reserves.purchased", { count: purchasedCredits, value: formatNumber(purchasedCredits) })}</p>
      )}
      {hasUnlimitedPurchasedCredits && <p>{t("dashboard.reserves.unlimitedPurchased")}</p>}
    </div>
  );
}
