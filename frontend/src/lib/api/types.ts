export interface ApiSuccess<T> {
	ok: true;
	data: T;
}

export interface ApiError {
	ok: false;
	error: string;
	errors?: Record<string, unknown>;
}

export type ApiEnvelope<T> = ApiSuccess<T> | ApiError;

export interface UserSummary {
	id: number;
	username: string;
	first_name: string;
	last_name: string;
	full_name: string;
	email: string;
}

export interface ProfileFields {
	preferred_role: 'CLAIMANT' | 'ASSIGNER' | string;
	role_title: string;
	department: string;
	bio: string;
}

export interface ProfileResponse extends ProfileFields {
	user: UserSummary;
}

export interface SettingsData {
	default_priority: Priority;
	default_dashboard: string;
	theme: Theme;
	compact_view: boolean;
	email_notifications: boolean;
	weekly_digest: boolean;
}

export type GroveRole = 'ADMIN' | 'MEMBER';
export type ProjectRole = 'GROVE_ADMIN' | 'OWNER' | 'MANAGER' | 'MEMBER';

export interface AuthMeAnonymous {
	authenticated: false;
}

export interface AuthMeAuthenticated {
	authenticated: true;
	user: UserSummary & { profile: ProfileFields };
	settings: Pick<SettingsData, 'theme' | 'compact_view'>;
	roles: {
		groves: Array<{ id: number; name: string; role: string }>;
		projects: Array<{ id: number; name: string; role: string }>;
	};
}

export type AuthMe = AuthMeAnonymous | AuthMeAuthenticated;

export type Theme = 'aether' | 'terrace' | 'mist';
export type SunMode = 'auto' | 'dawn' | 'day' | 'golden' | 'night';
export type Priority = 'LOW' | 'MED' | 'HIGH' | 'CRIT';
export type TaskStatus = 'OPEN' | 'CLAIMED' | 'IN_PROGRESS' | 'IN_REVIEW' | 'COMPLETED';

export interface GroveSummary {
	id: number;
	name: string;
	description: string;
	role: GroveRole;
	created_at: string;
}

export interface CreatedGrove {
	id: number;
	name: string;
	description: string;
	role: GroveRole;
}

export interface AddedGroveMember {
	user: UserSummary;
	role: string;
	grove_id: number;
}

export interface GroveMember {
	user: UserSummary;
	role: GroveRole;
	joined_at: string;
}

export interface GroveMembersResponse {
	grove_id: number;
	members: GroveMember[];
}

export interface ProjectSummary {
	id: number;
	name: string;
	description: string;
	owner_id: number;
	grove: { id: number; name: string } | null;
	role: ProjectRole;
	task_count: number;
	completed_count: number;
	progress_percent: number;
	created_at: string;
}

export interface ProjectMember {
	user: UserSummary;
	role: 'MANAGER' | 'MEMBER';
	assigned_by: UserSummary | null;
	joined_at: string;
}

export interface ProjectMembersResponse {
	project_id: number;
	owner: UserSummary;
	members: ProjectMember[];
}

export interface Gate {
	id: number;
	order: number;
	name: string;
	exit_criteria?: string;
	is_unlocked: boolean;
	is_passed: boolean;
	target_date: string | null;
	task_count?: number;
	completed_count?: number;
	dependencies?: number[];
}

export interface Sprint {
	id: number;
	project_id: number;
	name: string;
	goal: string;
	start_date: string | null;
	end_date: string | null;
	is_active: boolean;
}

export interface TaskLink {
	id: number;
	url: string;
	title: string;
}

export interface TaskComment {
	id: number;
	author: UserSummary;
	body: string;
	created_at: string;
}

export interface Task {
	id: number;
	project_id: number;
	gate: Gate | null;
	sprint_id: number | null;
	title: string;
	description: string;
	priority: Priority;
	effort_points: number;
	status: TaskStatus;
	is_multiclaimable: boolean;
	is_blocked: boolean;
	blocker_note: string;
	progress_notes: string;
	created_by: UserSummary | null;
	claimed_by: UserSummary | null;
	start_date: string | null;
	due_date: string | null;
	target_release_date: string | null;
	created_at: string;
	claimed_at: string | null;
	link_count?: number;
	comment_count?: number;
}

export interface TaskDetail extends Task {
	links: TaskLink[];
	comments: TaskComment[];
}

export interface TaskPoolClaimResponse extends Task {}

export interface BoardColumn {
	status: TaskStatus;
	label: string;
	tasks: Task[];
	count: number;
	effort_points: number;
}

export interface ProjectBoard {
	project: Pick<ProjectSummary, 'id' | 'name' | 'description'>;
	gates: Gate[];
	columns: BoardColumn[];
}

export interface BlockerResponse {
	task_id: number;
	is_blocked: boolean;
	blocker_note: string;
}

export interface ScheduleResponse {
	start: string;
	end: string;
	tasks: Task[];
}

export interface CreatedProject {
	project: ProjectSummary;
	initial_gate: Gate;
}

export interface GatePassResponse {
	gate: Gate;
	next_gate_unlocked: Gate | null;
}

export interface TaskDeleteResponse {
	deleted: true;
	task_id: number;
}

export interface LinkDeleteResponse {
	deleted: true;
	link_id: number;
}
