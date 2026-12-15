import "server-only";

import { cache } from "react";

import { api } from "@/lib/api";
import type { AIStatus, Dataset, Page, Profile, Project, Workspace } from "@dataanalix/shared-types";

/** Each is fetched at most once while one page is being rendered. */
export const getProfile = cache(() => api<Profile>("/me"));
export const getWorkspaces = cache(() => api<Page<Workspace>>("/workspaces?limit=100"));
export const getProjects = cache(() => api<Page<Project>>("/projects?limit=100"));
export const getDatasets = cache(() => api<Page<Dataset>>("/datasets?limit=100"));
export const getAIStatus = cache(() => api<AIStatus>("/ai/status"));
