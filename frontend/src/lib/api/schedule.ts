import { apiGet } from './client';
import type { ScheduleResponse } from './types';

export interface ScheduleQuery {
	start?: string;
	end?: string;
	project_id?: number;
}

export function getSchedule(query: ScheduleQuery = {}): Promise<ScheduleResponse> {
	const params = new URLSearchParams();
	if (query.start) params.set('start', query.start);
	if (query.end) params.set('end', query.end);
	if (query.project_id !== undefined) params.set('project_id', String(query.project_id));
	const suffix = params.size ? `?${params.toString()}` : '';
	return apiGet(`/api/v1/schedule/${suffix}`);
}
