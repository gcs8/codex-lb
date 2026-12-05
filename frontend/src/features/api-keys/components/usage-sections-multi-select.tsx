import { useCallback, useMemo } from "react";
import { ChevronsUpDown } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { parseUsageSections, USAGE_SECTION_LABELS, USAGE_SECTIONS, type UsageSection } from "@/features/api-keys/schemas";

export type UsageSectionsMultiSelectProps = {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
};

export function UsageSectionsMultiSelect({
  value,
  onChange,
  placeholder,
}: UsageSectionsMultiSelectProps) {
  const { t } = useTranslation();
  const placeholderLabel = placeholder ?? t("apiKeys.usageSections.allSections");
  const selected = useMemo(() => new Set(parseUsageSections(value)), [value]);

  const toggle = useCallback(
    (section: UsageSection) => {
      const next = new Set(selected);
      if (next.has(section)) {
        next.delete(section);
      } else {
        next.add(section);
      }
      onChange(Array.from(next).join(","));
    },
    [onChange, selected],
  );

  const labels = Array.from(selected, (section) => {
    const known = USAGE_SECTIONS.find((option) => option === section);
    return known ? t(`apiKeys.usageSections.${known}`, { defaultValue: USAGE_SECTION_LABELS[known] }) : section;
  });
  const allSelected = selected.size === USAGE_SECTIONS.length && USAGE_SECTIONS.every((section) => selected.has(section));
  const label = allSelected ? placeholderLabel : labels.join(", ") || t("common.options.none");

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button type="button" variant="outline" className="w-full justify-between font-normal">
          <span className="truncate text-left">{label}</span>
          <ChevronsUpDown className="ml-1 size-4 shrink-0 opacity-50" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-[var(--radix-dropdown-menu-trigger-width)]">
        {USAGE_SECTIONS.map((section) => (
          <DropdownMenuCheckboxItem
            key={section}
            checked={selected.has(section)}
            onCheckedChange={() => toggle(section)}
            onSelect={(event) => event.preventDefault()}
          >
            {t(`apiKeys.usageSections.${section}`, { defaultValue: USAGE_SECTION_LABELS[section] })}
          </DropdownMenuCheckboxItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
