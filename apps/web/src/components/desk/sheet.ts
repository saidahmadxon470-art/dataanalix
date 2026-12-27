"use client";

import { createContext } from "react";

import type { Question } from "@/lib/desk";

type Shown = { sheet: number | null; questions: readonly Question[] };

/** What the desk shows, for what stands on it: a question is about the same sheet. */
export const OnDesk = createContext<Shown>({ sheet: null, questions: [] });
