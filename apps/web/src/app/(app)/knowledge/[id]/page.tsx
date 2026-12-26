import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { createVersion } from "@/actions/knowledge";
import { Badge } from "@/components/badge";
import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { KnowledgeForm } from "@/components/knowledge-form";
import { ArchiveControl, ReviewControls } from "@/components/knowledge-review";
import { BackLink, Fold } from "@/components/ui";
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
  "send_data_out",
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

  const line = (...parts: (string | null | undefined)[]) => parts.filter(Boolean).join(", ");

  return (
    <>
      <BackLink href="/knowledge">{t("knowledge.back")}</BackLink>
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

      <Card className="max-w-3xl">
        <h2 className="text-lg font-semibold">{t("knowledge.live")}</h2>
        {live && !archived ? (
          <div className="mt-2 flex flex-col gap-3">
            <p className="text-sm text-muted">{t("knowledge.version", { n: live.version_no })}</p>
            <p className="font-medium break-words">{live.summary}</p>
            <p className="break-words whitespace-pre-wrap">{live.body}</p>
          </div>
        ) : (
          <p className="mt-2 text-muted">
            {archived ? t("knowledge.entryArchived") : t("knowledge.noLive")}
          </p>
        )}
      </Card>

      <Section title={t("knowledge.versions")}>
        <div className="flex max-w-3xl flex-col gap-4">
          {versions.map((version) => {
            const source = sourceOf(version.source_id);
            const high = version.flags.some((f) => f.severity === "high");
            return (
              <Card key={version.id} className="flex min-w-0 flex-col gap-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-lg font-semibold">
                    {t("knowledge.version", { n: version.version_no })}
                  </h3>
                  <Badge tone={STATUS_TONE[version.status]}>
                    {t(`knowledge.status_${version.status}`)}
                  </Badge>
                </div>
                <p className="font-medium break-words">{version.title}</p>
                <p className="break-words">{version.summary}</p>
                <p className="break-words whitespace-pre-wrap">{version.body}</p>
                <dl className="flex flex-col gap-1 text-sm">
                  {(
                    [
                      [
                        t("knowledge.field_difficulty"),
                        t(`knowledge.difficulty_${version.difficulty}`),
                      ],
                      [t("knowledge.field_topic"), line(version.topic, ...version.tags)],
                      [
                        t("knowledge.source"),
                        line(
                          source?.name,
                          source?.author,
                          source?.license,
                          source?.url,
                          version.source_ref,
                        ),
                      ],
                      [t("knowledge.changeNote"), version.change_note],
                      [t("knowledge.reviewNote"), version.review_note],
                    ] as const
                  )
                    .filter(([, value]) => value)
                    .map(([label, value]) => (
                      <div key={label} className="flex flex-wrap gap-x-2">
                        <dt className="text-muted">{label}</dt>
                        <dd className="min-w-0 break-words">{value}</dd>
                      </div>
                    ))}
                </dl>
                <p className="text-sm text-muted">
                  {line(
                    t("knowledge.createdBy", { id: short(version.created_by) }),
                    when(version.created_at),
                    version.reviewed_by &&
                      t("knowledge.reviewedBy", { id: short(version.reviewed_by) }),
                  )}
                </p>
                {version.flags.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="font-medium">{t("knowledge.flagsTitle")}</span>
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
        <Card className="flex max-w-3xl flex-col gap-4">
          <Fold label={t("knowledge.newVersionTitle")}>
            <p className="mb-4 text-sm text-muted">{t("knowledge.newVersionHint")}</p>
            <KnowledgeForm
              action={createVersion}
              sources={sources.data}
              identity={false}
              defaults={{ ...latest, tags: latest.tags }}
              hidden={{ entryId: entry.id }}
              submitLabel={t("knowledge.saveVersion")}
            />
          </Fold>
          <Fold label={t("knowledge.archive")}>
            <ArchiveControl entryId={entry.id} />
          </Fold>
        </Card>
      )}

      <Card className="max-w-3xl">
        <Fold label={t("knowledge.trail")}>
          <ul className="flex flex-col gap-3 text-sm">
            {events.map((event) => (
              <li key={event.id}>
                <span className="block font-medium">
                  {known(EVENTS, event.action)
                    ? t(`knowledge.event_${event.action}`)
                    : event.action}
                </span>
                <span className="text-muted">
                  {line(
                    when(event.created_at),
                    t("knowledge.by", { id: short(event.actor_id) }),
                    event.note,
                  )}
                </span>
              </li>
            ))}
          </ul>
        </Fold>
      </Card>
    </>
  );
}
