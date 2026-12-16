import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { isMetric, ordered, percent } from "@/lib/evaluation";
import { isUuid } from "@/lib/format";
import { one, query } from "@/lib/list-query";
import type { EvaluationComparison } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("evaluation"))("compareTitle") };
}

const cell = "px-4 py-2 text-left align-top";
const LISTS = ["regressed", "fixed", "changed_case", "only_base", "only_other"] as const;
const difference = (name: string, before: unknown, after: unknown) =>
  `${name}: ${String(before)} → ${String(after)}`;

export default async function ComparePage({ searchParams }: PageProps<"/evaluation/compare">) {
  const raw = await searchParams;
  const base = one(raw, "base");
  const other = one(raw, "other");
  if (!isUuid(base) || !isUuid(other)) notFound();
  const [t, found] = await Promise.all([
    getTranslations("evaluation"),
    api<EvaluationComparison>(`/evaluation/compare${query({ base, other })}`, { timeout: 20000 }),
  ]);
  if (!found.ok && found.status === 404) notFound();
  if (!found.ok) {
    const common = await getTranslations();
    return <ErrorState message={common("errors.unavailable")} retry={common("common.retry")} />;
  }
  const data = found.data;
  const rate = (value: number | null) => (value === null ? t("notMeasured") : percent(value));

  return (
    <>
      <Link href="/evaluation" className="text-sm text-muted underline">
        {t("back")}
      </Link>
      <PageHeader title={t("compareTitle")} description={t("compared", { n: data.compared })} />
      {Object.keys(data.differences).length > 0 && (
        <Card className="border-amber-200 !bg-amber-50 text-sm">
          <p>{t("differences")}</p>
          <ul className="mt-2 font-mono text-xs">
            {Object.entries(data.differences).map(([name, [before, after]]) => (
              <li key={name}>{difference(name, before, after)}</li>
            ))}
          </ul>
        </Card>
      )}
      <Card className="overflow-x-auto !p-0">
        <table className="w-full text-sm">
          <thead className="text-xs text-muted">
            <tr>
              {(["metric", "base", "other", "change"] as const).map((name) => (
                <th key={name} scope="col" className={cell}>
                  {t(name)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {ordered(data.metrics).map(([name, row]) => (
              <tr key={name}>
                <th scope="row" className={`${cell} font-medium`}>
                  {isMetric(name) ? t(`metric_${name}`) : name}
                </th>
                <td className={cell}>{rate(row.base)}</td>
                <td className={cell}>{rate(row.other)}</td>
                <td className={cell}>
                  {row.delta === null ? "-" : `${row.delta > 0 ? "+" : ""}${percent(row.delta)}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      {LISTS.map((key) => (
        <Section key={key} title={t(`list_${key}`, { n: data[key].length })}>
          {data[key].length > 0 && (
            <Card className="font-mono text-xs break-words">{data[key].join(", ")}</Card>
          )}
        </Section>
      ))}
    </>
  );
}
