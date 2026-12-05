import { useTranslation } from "react-i18next";

import { AlertMessage } from "@/components/alert-message";
import { Button } from "@/components/ui/button";
import { getErrorMessage } from "@/utils/errors";

export function QueryLoadError({ error, retry }: { error: unknown; retry: () => void }) {
  const { t } = useTranslation();
  return (
    <div role="alert" className="space-y-2">
      <AlertMessage variant="error">{getErrorMessage(error)}</AlertMessage>
      <Button size="sm" variant="outline" onClick={retry}>{t("common.actions.retry")}</Button>
    </div>
  );
}
