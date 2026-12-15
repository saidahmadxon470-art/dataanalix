import "server-only";

import { cache } from "react";

import { api } from "@/lib/api";
import type { AIStatus, AnalystConversation, AnalystConversationItem, Dataset, Page, Profile, Project, Workspace } from "@dataanalix/shared-types";

/** Each is fetched at most once while one page is being rendered. */
export const getProfile = cache(() => api<Profile>("/me"));
export const getWorkspaces = cache(() => api<Page<Workspace>>("/workspaces?limit=100"));
export const getProjects = cache(() => api<Page<Project>>("/projects?limit=100"));
export const getDatasets = cache(() => api<Page<Dataset>>("/datasets?limit=100"));
export const getAIStatus = cache(() => api<AIStatus>("/ai/status"));
export const getConversations = cache(() =>
  api<Page<AnalystConversationItem>>("/conversations?limit=50"),
);
export const getConversation = (id: string) => api<AnalystConversation>(`/conversations/${id}`);

/** Whether the signed-in user manages knowledge. An unreachable API counts as "no". */
export const getKnowledgeAccess = cache(async () => {
  const result = await api<{ admin: boolean }>("/knowledge/access");
  return result.ok && result.data.admin;
});
