import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { deleteConversation } from "@/actions/analyst";
import { ActionForm } from "@/components/action-form";
import { AnalystAsk } from "@/components/analyst-ask";
import { AnswerView } from "@/components/answer-view";
import { Menu } from "@/components/menu";
import { ErrorState } from "@/components/states";
import { BackLink } from "@/components/ui";
import { requireUser } from "@/lib/auth/session";
import { getAIStatus, getConversation } from "@/lib/data";
import { isUuid } from "@/lib/format";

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
      <BackLink href="/analyst">{t("analyst.title")}</BackLink>
      <div className="flex items-start justify-between gap-3 px-1">
        <div className="min-w-0">
          <h1 className="text-2xl font-bold tracking-tight break-words">{c.title}</h1>
          <p className="mt-1 text-muted">
            {c.dataset_id ? (
              <Link href={`/datasets/${c.dataset_id}`} className="break-words underline">
                {c.dataset_name}
              </Link>
            ) : (
              t("history.fileGone")
            )}
            {c.dataset_is_cleaned && `, ${t("analyst.cleaned")}`}
            {c.sheet > 0 &&
              `, ${lastAnswer?.answer?.dataset.sheet_name || t("analyst.sheet", { number: c.sheet + 1 })}`}
          </p>
        </div>
        <Menu
          label={t("datasets.more")}
          closeLabel={t("common.close")}
          items={[
            {
              label: t("analyst.delete"),
              icon: "trash",
              danger: true,
              dialog: {
                title: t("analyst.delete"),
                body: (
                  <div className="flex flex-col gap-4">
                    <p className="text-muted">{t("analyst.deleteBody")}</p>
                    <ActionForm
                      action={deleteConversation}
                      hidden={{ conversationId: c.id }}
                      submitLabel={t("analyst.deleteConfirm")}
                      variant="danger"
                    />
                  </div>
                ),
              },
            },
          ]}
        />
      </div>

      <ol className="flex min-w-0 flex-col gap-4" aria-label={t("analyst.history")}>
        {c.messages.map((message) => (
          <li key={message.id} className="flex min-w-0 flex-col">
            <h2 className="sr-only">
              {message.role === "user" ? t("analyst.you") : t("analyst.analyst")}
            </h2>
            {message.role === "user" ? (
              <p className="max-w-[85%] self-end rounded-card rounded-br-md bg-brand-600 px-5 py-3 break-words whitespace-pre-wrap text-white">
                {message.content}
              </p>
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

      <div className="glass-bar sticky bottom-24 z-10 rounded-card p-3 lg:bottom-4">
        <AnalystAsk
          conversationId={c.id}
          disabled={!(status.ok && status.data.available) || c.dataset_id === null}
        />
      </div>
    </>
  );
}
