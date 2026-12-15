import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { createVersion } from "@/actions/knowledge";
import { Badge } from "@/components/badge";
import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { KnowledgeForm } from "@/components/knowledge-form";
import { ArchiveControl, ReviewControls } from "@/components/knowledge-review";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import { STATUS_TONE } from "@/lib/knowledge";
import type { KnowledgeEntryDetail, KnowledgeSource } from "@dataanalix/shared-types";

const short = (id: string | null) => (id ? id.slice(0, 8) : "-");
const FLAGS = [
  "override_instructions",
  "role_takeover",
  "prompt_markers",
  "reveal_secrets",
  "bypass_validation",
  "fabricated_numbers",
  "run_code",
  "markup",
  "tool_request",
  "near_duplicate",
] as const;
const EVENTS = [
  "created",
  "pending_review",
  "approved",
  "rejected",
  "archived",
  "draft",
  "entry_archived",
  "restored",
] as const;
const known = <T extends string>(list: readonly T[], value: string): value is T =>
  (list as readonly string[]).includes(value);

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("knowledge"))("title") };
}

export default async function KnowledgeEntryPage({ params }: PageProps<"/knowledge/[id]">) {
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const user = await requireUser();
  const [t, format, detail, sources] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<KnowledgeEntryDetail>(`/knowledge/entries/${id}`),
    api<KnowledgeSource[]>("/knowledge/sources"),
  ]);
  if (!detail.ok && detail.status === 404) notFound();
  if (!detail.ok || !sources.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const { entry, versions, events } = detail.data;
  const archived = detail.data.archived_at !== null;
  const live = versions.find((v) => v.id === detail.data.active_version_id);
  const latest = versions[0];
  const sourceOf = (sourceId: string | null) => sources.data.find((s) => s.id === sourceId);
  const when = (value: string) => format.dateTime(new Date(value), "date");

  return (
    <>
      <Link href="/knowledge" className="text-sm text-brand-700 underline">
        {t("knowledge.back")}
      </Link>
      <PageHeader
        title={latest.title}
        description={t("knowledge.entryLine", {
          category: t(`knowledge.category_${entry.category}`),
          language: t(`knowledge.lang_${entry.language}`),
          n: entry.version_no,
        })}
        actions={
          <Badge tone={STATUS_TONE[entry.status]}>{t(`knowledge.status_${entry.status}`)}</Badge>
        }
      />

      <Section title={t("knowledge.live")}>
        {live && !archived ? (
          <Card className="flex flex-col gap-2">
            <p className="text-xs text-muted">{t("knowledge.version", { n: live.version_no })}</p>
            <p className="text-sm font-medium break-words">{live.summary}</p>
            <p className="text-sm break-words whitespace-pre-wrap">{live.body}</p>
          </Card>
        ) : (
          <p className="text-sm text-muted">
            {archived ? t("knowledge.entryArchived") : t("knowledge.noLive")}
          </p>
        )}
      </Section>

      <Section title={t("knowledge.versions")}>
        <div className="flex flex-col gap-3">
          {versions.map((version) => {
            const source = sourceOf(version.source_id);
            const high = version.flags.some((f) => f.severity === "high");
            return (
              <Card key={version.id} className="flex min-w-0 flex-col gap-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold">
                    {t("knowledge.version", { n: version.version_no })}
                  </h3>
                  <Badge tone={STATUS_TONE[version.status]}>
                    {t(`knowledge.status_${version.status}`)}
                  </Badge>
                </div>
                <p className="text-sm font-medium break-words">{version.title}</p>
                <p className="text-sm break-words">{version.summary}</p>
                <p className="text-sm break-words whitespace-pre-wrap">{version.body}</p>
                <p className="text-xs text-muted">
                  {[
                    t(`knowledge.difficulty_${version.difficulty}`),
                    version.topic,
                    version.tags.join(", "),
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                <p className="text-xs break-words text-muted">
                  <strong className="font-medium">{t("knowledge.source")}:</strong>{" "}
                  {[
                    source?.name,
                    source?.author,
                    source?.license,
                    source?.url,
                    version.source_ref,
                  ]
                    .filter(Boolean)
                    .join(" · ") || "-"}
                </p>
                <p className="text-xs text-muted">
                  {[
                    t("knowledge.createdBy", { id: short(version.created_by) }),
                    when(version.created_at),
                    version.reviewed_by
                      ? t("knowledge.reviewedBy", { id: short(version.reviewed_by) })
                      : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                {version.change_note && (
                  <p className="text-xs text-muted">
                    {t("knowledge.changeNote")}: {version.change_note}
                  </p>
                )}
                {version.review_note && (
                  <p className="text-xs text-muted">
                    {t("knowledge.reviewNote")}: {version.review_note}
                  </p>
                )}
                {version.flags.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <strong className="font-medium">{t("knowledge.flagsTitle")}:</strong>
                    {version.flags.map((flag) => (
                      <Badge key={flag.code} tone={flag.severity === "high" ? "bad" : "wait"}>
                        {known(FLAGS, flag.code) ? t(`knowledge.flag_${flag.code}`) : flag.code}
                      </Badge>
                    ))}
                  </div>
                )}
                {!archived && (
                  <ReviewControls
                    versionId={version.id}
                    status={version.status}
                    blocked={high}
                    own={version.created_by === user.id}
                  />
                )}
              </Card>
            );
          })}
        </div>
      </Section>

      {!archived && (
        <>
          <Section title={t("knowledge.newVersionTitle")}>
            <Card className="max-w-2xl">
              <p className="mb-3 text-sm text-muted">{t("knowledge.newVersionHint")}</p>
              <KnowledgeForm
                action={createVersion}
                sources={sources.data}
                identity={false}
                defaults={{ ...latest, tags: latest.tags }}
                hidden={{ entryId: entry.id }}
                submitLabel={t("knowledge.saveVersion")}
              />
            </Card>
          </Section>
          <Section title={t("knowledge.archive")}>
            <Card className="max-w-2xl">
              <ArchiveControl entryId={entry.id} />
            </Card>
          </Section>
        </>
      )}

      <Section title={t("knowledge.trail")}>
        <Card className="!p-0">
          <ul className="divide-y divide-line text-sm">
            {events.map((event) => (
              <li key={event.id} className="flex flex-wrap items-center gap-x-3 px-4 py-2">
                <span className="font-medium">
                  {known(EVENTS, event.action)
                    ? t(`knowledge.event_${event.action}`)
                    : event.action}
                </span>
                <span className="text-xs text-muted">
                  {[t("knowledge.by", { id: short(event.actor_id) }), when(event.created_at), event.note]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </li>
            ))}
          </ul>
        </Card>
      </Section>
    </>
  );
}
