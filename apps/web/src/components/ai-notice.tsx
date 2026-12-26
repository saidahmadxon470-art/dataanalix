import { useTranslations } from "next-intl";

import { Icon } from "./icons";
import { Fold } from "./ui";

/** What leaves the site with a question, before anything does. */
export function AINotice({ free }: { free: boolean }) {
  const t = useTranslations("analyst");
  return (
    <div className="flex items-start gap-2 text-sm text-muted">
      <Icon name="shield" className="mt-0.5 size-5 shrink-0 text-brand-600" />
      <div className="min-w-0">
        <p>{t(free ? "noticeFree" : "notice")}</p>
        <Fold label={t("noticeMore")}>
          <ul className="list-disc pl-5">
            <li>{t("noticeSent")}</li>
            <li>{t("noticeKept")}</li>
            {free && <li>{t("noticeRead")}</li>}
          </ul>
        </Fold>
      </div>
    </div>
  );
}
