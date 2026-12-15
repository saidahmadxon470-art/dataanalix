import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { deleteConversation } from "@/actions/analyst";
import { ActionForm } from "@/components/action-form";
import { AnalystAsk } from "@/components/analyst-ask";
import { AnswerView } from "@/components/answer-view";
import { Badge } from "@/components/badge";
import { Card, PageHeader } from "@/components/card";
import { ErrorState } from "@/components/states";
import { requireUser } from "@/lib/auth/session";
import { getAIStatus, getConversation } from "@/lib/data";
import { isUuid } from "@/lib/format";

const NONE = "–";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("analyst"))("title") };
}

export default async function ConversationPage({ params }: PageProps<"/analyst/[id]">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, result, status] = await Promise.all([getTranslations(), getConversation(id), getAIStatus()]);
  if (!result.ok) {
    // Someone else's conversation looks exactly like one that does not exist.
    if (result.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const c = result.data;
  const lastAnswer = [...c.messages].reverse().find((m) => m.role === "assistant");

  return (
    <>
      <PageHeader
        title={c.title}
        actions={
          <Link href="/analyst" className="text-sm text-brand-700 underline">
            {t("analyst.back")}
          </Link>
        }
      />
      <Card className="flex flex-wrap items-center gap-2 text-sm">
        {c.dataset_id ? (
          <Link href={`/datasets/${c.dataset_id}`} className="font-medium break-words underline">
            {c.dataset_name}
          </Link>
        ) : (
          <span className="text-muted">{NONE}</span>
        )}
        <Badge tone={c.dataset_is_cleaned ? "brand" : "neutral"}>
          {c.dataset_is_cleaned ? t("analyst.cleaned") : t("analyst.original")}
        </Badge>
        <span className="text-muted">{t("analyst.sheet", { number: c.sheet + 1 })}</span>
      </Card>

      <ol className="flex flex-col gap-4" aria-label={t("analyst.history")}>
        {c.messages.map((message) => (
          <li key={message.id} className="flex min-w-0 flex-col gap-1">
            <span className="text-xs font-medium text-muted">
              {message.role === "user" ? t("analyst.you") : t("analyst.analyst")}
            </span>
            {message.role === "user" ? (
              <div className="max-w-prose rounded-card bg-brand-50 p-4 text-sm break-words whitespace-pre-wrap">
                {message.content}
              </div>
            ) : (
              <AnswerView
                message={message}
                conversationId={c.id}
                latest={message.id === lastAnswer?.id}
              />
            )}
          </li>
        ))}
      </ol>

      <Card>
        <AnalystAsk
          conversationId={c.id}
          disabled={!(status.ok && status.data.available) || c.dataset_id === null}
        />
      </Card>

      <details className="text-sm">
        <summary className="cursor-pointer text-red-700">{t("analyst.delete")}</summary>
        <div className="mt-3 flex max-w-md flex-col gap-3">
          <p className="text-muted">{t("analyst.deleteBody")}</p>
          <ActionForm
            action={deleteConversation}
            hidden={{ conversationId: c.id }}
            submitLabel={t("analyst.deleteConfirm")}
            variant="danger"
          />
        </div>
      </details>
    </>
  );
}
