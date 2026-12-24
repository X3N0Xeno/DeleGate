import { apiDelete, apiGet, apiPatch, apiPost } from './client';
import type {
	BlockerResponse,
	GatePassResponse,
	LinkDeleteResponse,
	ScheduleResponse,
	Task,
	TaskComment,
	TaskDetail,
	TaskDeleteResponse,
	TaskLink,
	TaskStatus
} from './types';

export interface TaskCreate {
	title: string;
	gate_id: number;
	description?: string;
	priority?: Task['priority'];
	effort_points?: number;
	start_date?: string | null;
	due_date?: string | null;
	target_release_date?: string | null;
	is_multiclaimable?: boolean;
}

export type TaskUpdate = Partial<
	Pick<
		Task,
		| 'title'
		| 'description'
		| 'priority'
		| 'effort_points'
		| 'is_multiclaimable'
		| 'progress_notes'
		| 'start_date'
		| 'due_date'
		| 'target_release_date'
	>
> & { gate_id?: number; sprint_id?: number | null };

export function getPool(projectId?: number): Promise<Task[]> {
	const query = projectId === undefined ? '' : `?project_id=${encodeURIComponent(projectId)}`;
	return apiGet(`/api/v1/pool/${query}`);
}

export function createTask(projectId: number, body: TaskCreate): Promise<Task> {
	return apiPost(`/api/v1/projects/${projectId}/tasks/`, body);
}

export function getTask(taskId: number): Promise<TaskDetail> {
	return apiGet(`/api/v1/tasks/${taskId}/`);
}

export function updateTask(taskId: number, changes: TaskUpdate): Promise<Task> {
	return apiPatch(`/api/v1/tasks/${taskId}/edit/`, changes);
}

export function deleteTask(taskId: number): Promise<TaskDeleteResponse> {
	return apiDelete(`/api/v1/tasks/${taskId}/edit/`);
}

export function claimTask(taskId: number): Promise<Task> {
	return apiPost(`/api/v1/tasks/${taskId}/claim/`);
}

export function updateTaskStatus(taskId: number, status: TaskStatus): Promise<Task> {
	return apiPost(`/api/v1/tasks/${taskId}/status/`, { status });
}

export function updateBlocker(
	taskId: number,
	body: { is_blocked: boolean; blocker_note?: string }
): Promise<BlockerResponse> {
	return apiPatch(`/api/v1/tasks/${taskId}/blocker/`, body);
}

export function getTaskComments(taskId: number): Promise<TaskComment[]> {
	return apiGet(`/api/v1/tasks/${taskId}/comments/`);
}

export function addTaskComment(taskId: number, body: string): Promise<TaskComment> {
	return apiPost(`/api/v1/tasks/${taskId}/comments/`, { body });
}

export function addTaskLink(
	taskId: number,
	body: { url: string; title?: string }
): Promise<TaskLink> {
	return apiPost(`/api/v1/tasks/${taskId}/links/`, body);
}

export function deleteTaskLink(taskId: number, linkId: number): Promise<LinkDeleteResponse> {
	return apiDelete(`/api/v1/tasks/${taskId}/links/${linkId}/`);
}

export function passGate(gateId: number): Promise<GatePassResponse> {
	return apiPost(`/api/v1/gates/${gateId}/pass/`);
}

