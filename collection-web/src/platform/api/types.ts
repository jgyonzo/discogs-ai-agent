// Aliases over the generated API description. Nothing here is hand-typed:
// a change in the backend's published file changes these types.
import type { components } from './schema';

type S = components['schemas'];

export type SectionId = 'scan' | 'chat' | 'collection';
export type Me = S['MeResponse'];
export type PlatformStatus = S['PlatformStatusResponse'];
export type CollectionStateView = S['CollectionStateView'];
export type SyncView = S['SyncStatusView'];

export type Candidate = S['Candidate'];
export type DuplicateStatus = S['DuplicateStatus'];
export type ScanResult = S['ScanResponse'];
export type VersionsResult = S['VersionsResponse'];
export type AddResult = S['AddResponse'];
export type SessionLog = S['SessionResponse'];
export type ScanOutcome = S['ScanCycleOutcome'];

export type RecordsBlock = S['RecordsBlock'];
export type PlaylistBlock = S['PlaylistBlock'];
export type RecordRow = S['RecordRow'];
export type Block = RecordsBlock | PlaylistBlock;
export type PendingPlan = S['PendingPlanV1'];
export type MessageReply = S['MessageResponseV1'];
export type History = S['HistoryResponseV1'];
export type HistoryEntry = S['ChatEntryV1'];
export type MoveOutcome = S['MoveOutcomeView'];
export type PlanConfirmed = S['PlanConfirmResponse'];
export type PlanFromScans = S['PlanFromScansResponse'];

export type CollectionStatus = S['CollectionStatusResponse'];
export type Folders = S['FoldersResponse'];
export type FolderView = S['FolderView'];
