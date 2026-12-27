/**
 * Types shared with the frontend. `api.d.ts` is generated from the API's OpenAPI schema,
 * so change the Pydantic models and run `npm run generate:types` instead of editing it.
 */
import type { components } from "./api";

type Schemas = components["schemas"];

export type HealthResponse = Schemas["HealthResponse"];
export type ApiError = Schemas["ErrorResponse"];

export type TelegramStart = Schemas["TelegramStart"];
export type TelegramGrant = Schemas["TelegramGrant"];

export type Workspace = Schemas["Workspace"];
export type WorkspaceCreate = Schemas["WorkspaceCreate"];
export type WorkspaceUpdate = Schemas["WorkspaceUpdate"];

export type Project = Schemas["ProjectSummary"];
export type ProjectCreate = Schemas["ProjectCreate"];
export type ProjectUpdate = Schemas["ProjectUpdate"];

export type Dataset = Schemas["DatasetListItem"];
export type DatasetImpact = Schemas["DatasetImpact"];
export type DatasetCreate = Schemas["DatasetCreate"];
export type DatasetUpdate = Schemas["DatasetUpdate"];
export type UploadLimits = Schemas["UploadLimits"];
export type UploadRequest = Schemas["UploadRequest"];
export type UploadStart = Schemas["UploadStart"];
export type Preview = Schemas["Preview"];
export type ReadingNote = Schemas["ReadingNote"];
export type DataProfile = Schemas["DataProfile"];
export type CleaningPreview = Schemas["CleaningPreview"];
export type CleaningStep = Schemas["CleaningRequest"]["steps"][number];

export type AnalysisRun = Schemas["AnalysisRun"];
export type AnalysisRunListItem = Schemas["AnalysisRunListItem"];
export type Chart = Schemas["ChartListItem"];
export type ChartConfig = Schemas["ChartRequest"]["config"];
export type ChartData = Schemas["ChartData"];

export type Report = Schemas["Report"];
export type ReportListItem = Schemas["ReportListItem"];
export type ReportCreate = Schemas["ReportCreate"];
export type SalesColumnsGuess = Schemas["SalesColumnsGuess"];

export type Profile = Schemas["Profile"];
export type ProfileUpdate = Schemas["ProfileUpdate"];

export interface Page<T> {
  items: T[];
  limit: number;
  offset: number;
  /** Rows that match in all; absent from lists that do not search. */
  total?: number;
}

export type Overview = Schemas["Overview"];
export type ActivityItem = Schemas["ActivityItem"];

export type AIStatus = Schemas["AIStatus"];
export type AICheck = Schemas["AICheck"];

export type AnalystAnswer = Schemas["Answer"];
export type AnalystStep = Schemas["AnswerStep"];
export type AnalystMessage = Schemas["ConversationMessage"];
export type AnalystConversation = Schemas["Conversation"];
export type AnalystConversationItem = Schemas["ConversationListItem"];
export type AnalystExchange = Schemas["AskResponse"];
export type AnalystPlan = Schemas["AnalysisPlan"];
export type AnalystPlanStep = Schemas["PlanStep"];
export type AnalystNameChoice = Schemas["NameChoice"];
export type AnalystNameRead = Schemas["NameRead"];
export type AnalystCounted = Schemas["Counted"];

export type Verification = Schemas["Verification"];
export type VerificationCheck = Schemas["VerificationCheck"];
export type VerificationStatus = Schemas["Verification"]["status"];

export type KnowledgeAccess = Schemas["KnowledgeAccess"];
export type KnowledgeEntryItem = Schemas["KnowledgeEntryItem"];
export type KnowledgeEntryDetail = Schemas["KnowledgeEntryDetail"];
export type KnowledgeVersion = Schemas["KnowledgeVersion"];
export type KnowledgeSource = Schemas["KnowledgeSource"];
export type KnowledgeEvent = Schemas["KnowledgeEvent"];
export type KnowledgeHit = Schemas["KnowledgeHit"];

export type EvaluationRunItem = Schemas["EvaluationRunItem"];
export type EvaluationRun = Schemas["EvaluationRun"];
export type EvaluationResult = Schemas["EvaluationResult"];
export type EvaluationComparison = Schemas["EvaluationComparison"];
export type EvaluationRate = Schemas["Rate"];
export type Usage = Schemas["Usage"];
export type UsageLimit = Schemas["UsageLimit"];
export type UsageAI = Schemas["UsageAI"];
export type UsageModel = Schemas["UsageModel"];
export type AccountEvent = Schemas["AccountEvent"];

export type Dashboard = Schemas["Dashboard"];
export type DashboardRequest = Schemas["DashboardRequest"];
export type DashboardCard = Schemas["DashboardCard"];
export type DashboardPanel = Schemas["DashboardPanel"];
export type DashboardPoint = Schemas["DashboardPoint"];
export type DashboardRow = Schemas["DashboardRow"];
export type DashboardInsight = Schemas["DashboardInsight"];
export type DashboardRoles = Schemas["DashboardColumns"];
export type DashboardWhy = Schemas["DashboardWhy"];
export type WhyEvent = Schemas["WhyEvent"];
export type WhyPart = Schemas["WhyPart"];
export type WhyRow = Schemas["WhyRow"];
export type DayNote = Schemas["DayNote"];

export type CombineRequest = Schemas["CombineRequest"];
export type CombinePreview = Schemas["CombinePreview"];
export type CombineSummary = Schemas["CombineSummary"];
