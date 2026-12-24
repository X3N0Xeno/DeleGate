<script lang="ts">
	import { onMount } from 'svelte';
	import { getSchedule } from '#lib/api/schedule';
	import { messageFromError } from '#lib/api/form-errors';
	import type { ScheduleResponse, Task, TaskStatus } from '#lib/api/types';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import LoadingSkeleton from '#lib/components/LoadingSkeleton.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import TaskDrawer from '#lib/components/TaskDrawer.svelte';
	import { authState } from '#lib/stores/auth.svelte';
	import { notify } from '#lib/stores/toasts.svelte';
	import { projectsState, refreshWorkspace } from '#lib/stores/projects.svelte';

	type CalendarView = 'month' | 'agenda';
	interface ScheduleEvent {
		task: Task;
		date: string;
		starts: boolean;
		due: boolean;
		release: boolean;
		continues: boolean;
	}

	const statuses: TaskStatus[] = ['OPEN', 'CLAIMED', 'IN_PROGRESS', 'IN_REVIEW', 'COMPLETED'];
	const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
	const today = new Date();
	const todayKey = toDateKey(today);

	let schedule = $state<ScheduleResponse | null>(null);
	let loading = $state(true);
	let error = $state('');
	let view = $state<CalendarView>('month');
	let startInput = $state('');
	let endInput = $state('');
	let projectFilter = $state('all');
	let mineOnly = $state(false);
	let blockedOnly = $state(false);
	let selectedStatuses = $state<TaskStatus[]>([...statuses]);
	let selectedTaskId = $state<number | null>(null);
	let requestVersion = 0;

	let filteredTasks = $derived(
		(schedule?.tasks ?? []).filter((task) => {
			if (mineOnly && task.claimed_by?.id !== authState.me?.user.id) return false;
			if (blockedOnly && !task.is_blocked) return false;
			return selectedStatuses.includes(task.status);
		})
	);
	let displayedMonth = $derived(startInput.slice(0, 7));
	let rangeSpansMonths = $derived(
		startInput.length >= 7 && endInput.length >= 7 && startInput.slice(0, 7) !== endInput.slice(0, 7)
	);
	let startOnlyCount = $derived(filteredTasks.filter((task) => task.start_date && !task.due_date).length);
	let dueOnlyCount = $derived(filteredTasks.filter((task) => task.due_date && !task.start_date).length);
	let monthDays = $derived(makeMonthGrid(startInput));
	let monthWeeks = $derived(Array.from({ length: 6 }, (_, index) => monthDays.slice(index * 7, index * 7 + 7)));
	let agendaDates = $derived(makeAgendaDates(filteredTasks, startInput, endInput));

	onMount(async () => {
		const initial = monthRange(new Date());
		startInput = initial.start;
		endInput = initial.end;
		if (!projectsState.items.length) {
			void refreshWorkspace().catch((reason: unknown) => {
				notify(messageFromError(reason, 'Project filters could not be loaded.'), 'warning');
			});
		}
		await loadSchedule(initial.start, initial.end);
	});

	async function loadSchedule(start = startInput, end = endInput): Promise<void> {
		const version = ++requestVersion;
		loading = true;
		error = '';
		schedule = null;
		if (!start || !end) {
			error = 'Choose both a start date and an end date.';
			loading = false;
			return;
		}
		try {
			const result = await getSchedule({
				start,
				end,
				project_id: projectFilter === 'all' ? undefined : Number(projectFilter)
			});
			if (version === requestVersion) schedule = result;
		} catch (reason) {
			if (version === requestVersion) {
				error = messageFromError(reason, 'The schedule could not be loaded.');
			}
		} finally {
			if (version === requestVersion) loading = false;
		}
	}

	async function applyRange(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		await loadSchedule(startInput, endInput);
	}

	async function changeProject(event: Event): Promise<void> {
		projectFilter = (event.currentTarget as HTMLSelectElement).value;
		await loadSchedule();
	}

	async function changePeriod(direction: -1 | 1): Promise<void> {
		if (view === 'month') {
			const anchor = parseDate(startInput) ?? new Date();
			anchor.setDate(1);
			anchor.setMonth(anchor.getMonth() + direction);
			const range = monthRange(anchor);
			startInput = range.start;
			endInput = range.end;
		} else {
			const start = parseDate(startInput);
			const end = parseDate(endInput);
			if (!start || !end) return;
			const days = Math.max(1, Math.round((end.getTime() - start.getTime()) / 86_400_000) + 1);
			start.setDate(start.getDate() + direction * days);
			end.setDate(end.getDate() + direction * days);
			startInput = toDateKey(start);
			endInput = toDateKey(end);
		}
		await loadSchedule();
	}

	async function goToToday(): Promise<void> {
		if (view === 'month') {
			const range = monthRange(new Date());
			startInput = range.start;
			endInput = range.end;
		} else {
			startInput = todayKey;
			endInput = todayKey;
		}
		await loadSchedule();
	}

	function toggleStatus(status: TaskStatus): void {
		selectedStatuses = selectedStatuses.includes(status)
			? selectedStatuses.filter((item) => item !== status)
			: [...selectedStatuses, status];
	}

	function showAllStatuses(): void {
		selectedStatuses = [...statuses];
	}

	function eventsOnDate(date: string): ScheduleEvent[] {
		if (!isWithinRange(date, startInput, endInput)) return [];
		return filteredTasks.flatMap((task) => {
			const starts = task.start_date === date;
			const due = task.due_date === date;
			const release = task.target_release_date === date;
			const continues =
				Boolean(task.start_date && task.due_date) &&
				task.start_date! < date &&
				date < task.due_date!;
			if (!starts && !due && !release && !continues) return [];
			return [{ task, date, starts, due, release, continues }];
		});
	}

	function eventDescription(item: ScheduleEvent): string {
		const labels = [
			item.starts ? 'starts' : '',
			item.due ? 'due' : '',
			item.release ? 'target release' : '',
			item.continues ? 'in progress' : ''
		].filter(Boolean);
		return `${item.task.title}, ${labels.join(', ')}, ${item.task.effort_points} effort points`;
	}

	function eventLabels(item: ScheduleEvent): string {
		return [
			item.starts ? 'Starts' : '',
			item.due ? 'Due' : '',
			item.release ? 'Target release' : '',
			item.continues ? 'Scheduled' : ''
		]
			.filter(Boolean)
			.join(' · ');
	}

	function projectName(task: Task): string {
		return projectsState.items.find((project) => project.id === task.project_id)?.name ?? `Project ${task.project_id}`;
	}

	function isWithinRange(date: string, start: string, end: string): boolean {
		return Boolean(start && end && date >= start && date <= end);
	}

	async function taskUpdated(_task: Task): Promise<void> {
		await loadSchedule();
	}

	async function taskDeleted(_taskId: number): Promise<void> {
		selectedTaskId = null;
		await loadSchedule();
	}

	function parseDate(value: string): Date | null {
		if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
		const [year, month, day] = value.split('-').map(Number);
		const date = new Date(year, month - 1, day);
		return date.getFullYear() === year && date.getMonth() === month - 1 && date.getDate() === day
			? date
			: null;
	}

	function toDateKey(date: Date): string {
		return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
	}

	function monthRange(date: Date): { start: string; end: string } {
		const first = new Date(date.getFullYear(), date.getMonth(), 1);
		const last = new Date(date.getFullYear(), date.getMonth() + 1, 0);
		return { start: toDateKey(first), end: toDateKey(last) };
	}

	function makeMonthGrid(start: string): string[] {
		const anchor = parseDate(start);
		if (!anchor) return [];
		const first = new Date(anchor.getFullYear(), anchor.getMonth(), 1);
		const mondayOffset = (first.getDay() + 6) % 7;
		first.setDate(first.getDate() - mondayOffset);
		return Array.from({ length: 42 }, (_, index) => {
			const date = new Date(first);
			date.setDate(first.getDate() + index);
			return toDateKey(date);
		});
	}

	function makeAgendaDates(tasks: Task[], start: string, end: string): string[] {
		const dates = new Set<string>();
		for (const task of tasks) {
			for (const date of [task.start_date, task.due_date, task.target_release_date]) {
				if (date && isWithinRange(date, start, end)) dates.add(date);
			}
		}
		return [...dates].sort();
	}

	function formatLongDate(value: string): string {
		const date = parseDate(value);
		return date
			? new Intl.DateTimeFormat(undefined, { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' }).format(date)
			: value;
	}

	function formatDate(value: string | null): string {
		const date = value ? parseDate(value) : null;
		return date
			? new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(date)
			: 'Unscheduled';
	}

	function monthLabel(value: string): string {
		const date = parseDate(value);
		return date ? new Intl.DateTimeFormat(undefined, { month: 'long', year: 'numeric' }).format(date) : 'Schedule';
	}
</script>

<svelte:head>
	<title>Schedule · DeleGate</title>
</svelte:head>

<div class="page">
<header class="page-head schedule-head">
	<div>
		<p class="eyebrow">Time and milestones</p>
		<h1 class="page-title">Schedule</h1>
		<p class="page-sub">See dated work across the projects you can access, then open a task for its full details.</p>
	</div>
	<div class="view-toggle" role="group" aria-label="Schedule view">
		<button class={['btn btn-quiet', view === 'month' && 'active']} type="button" aria-pressed={view === 'month'} onclick={() => (view = 'month')}>Month</button>
		<button class={['btn btn-quiet', view === 'agenda' && 'active']} type="button" aria-pressed={view === 'agenda'} onclick={() => (view = 'agenda')}>Agenda</button>
	</div>
</header>

<section class="schedule-controls sheet-section" aria-label="Schedule filters and date range">
	<div class="period-controls">
		<button class="btn btn-quiet icon-button previous-period" type="button" aria-label="Previous period" onclick={() => void changePeriod(-1)}>
			<svg class="ico" aria-hidden="true"><use href="#i-chevron" /></svg>
		</button>
		<button class="btn btn-quiet today-button" type="button" onclick={() => void goToToday()}>Today</button>
		<button class="btn btn-quiet icon-button next-period" type="button" aria-label="Next period" onclick={() => void changePeriod(1)}>
			<svg class="ico" aria-hidden="true"><use href="#i-chevron" /></svg>
		</button>
		<h2 class="period-label">{view === 'month' ? monthLabel(startInput) : `${formatDate(startInput)} – ${formatDate(endInput)}`}</h2>
	</div>
	<form class="range-form" onsubmit={applyRange}>
		<label class="field">
			<span>Start date</span>
			<input class="input" type="date" bind:value={startInput} required />
		</label>
		<label class="field">
			<span>End date</span>
			<input class="input" type="date" bind:value={endInput} required />
		</label>
		<button class="btn btn-quiet apply-button" type="submit" disabled={loading}>Apply range</button>
	</form>
	<label class="field project-filter">
		<span>Project</span>
		<select class="select" value={projectFilter} onchange={changeProject}>
			<option value="all">All accessible projects</option>
			{#each projectsState.items as project (project.id)}
				<option value={String(project.id)}>{project.name}</option>
			{/each}
		</select>
	</label>
</section>

<section class="filter-panel sheet-section" aria-label="Task filters">
	<label class="check-filter">
		<input type="checkbox" bind:checked={mineOnly} />
		<span>Mine only</span>
	</label>
	<label class="check-filter">
		<input type="checkbox" bind:checked={blockedOnly} />
		<span>Blocked</span>
	</label>
	<div class="status-filters" role="group" aria-label="Filter by status">
		{#each statuses as status (status)}
			<button
				class={['status-filter', selectedStatuses.includes(status) && 'selected']}
				type="button"
				aria-pressed={selectedStatuses.includes(status)}
				onclick={() => toggleStatus(status)}
			>{status.replaceAll('_', ' ')}</button>
		{/each}
		<button class="show-all" type="button" onclick={showAllStatuses}>All</button>
	</div>
	<p class="task-count" aria-live="polite">{loading ? 'Loading…' : `${filteredTasks.length} ${filteredTasks.length === 1 ? 'task' : 'tasks'}`}</p>
</section>

{#if startOnlyCount || dueOnlyCount}
	<p class="date-note" role="note">
		{#if startOnlyCount}{startOnlyCount} {startOnlyCount === 1 ? 'task has' : 'tasks have'} a start date but no due date; shown on its start date.{/if}
		{#if startOnlyCount && dueOnlyCount}<span> </span>{/if}
		{#if dueOnlyCount}{dueOnlyCount} {dueOnlyCount === 1 ? 'task has' : 'tasks have'} a due date but no start date; shown on its due date.{/if}
	</p>
{/if}

{#if rangeSpansMonths && view === 'month'}
	<p class="date-note" role="note">This range spans more than one month; showing the complete Agenda so no selected dates are hidden.</p>
{/if}

{#if error}
	<ErrorBanner message={error} retry={() => void loadSchedule()} />
{:else if loading}
	<LoadingSkeleton rows={5} />
{:else if filteredTasks.length === 0}
	<EmptyState
		title={schedule?.tasks.length ? 'No tasks match these filters' : 'Nothing scheduled in this range'}
		description={schedule?.tasks.length ? 'Adjust the project, status, Mine only, or Blocked filters.' : 'No dated tasks were returned for this project and date range.'}
	>
		{#if selectedStatuses.length !== statuses.length}<button class="btn btn-quiet" type="button" onclick={showAllStatuses}>Show all statuses</button>{/if}
	</EmptyState>
{:else if view === 'month' && !rangeSpansMonths}
	<section class="calendar-grid" aria-label={`${monthLabel(startInput)} calendar`}>
		<div class="calendar-weekdays-row" aria-hidden="true">
			{#each weekdays as weekday, index (weekday)}
				<span class={index > 4 ? 'calendar-weekday is-weekend' : 'calendar-weekday'}>{weekday}</span>
			{/each}
		</div>
		{#each monthWeeks as week, weekIndex (weekIndex)}
			<div class="calendar-week-row">
				{#each week as date (date)}
					<section
						class={[
							'calendar-day-cell',
							date.slice(0, 7) !== displayedMonth && 'is-other-month',
							!isWithinRange(date, startInput, endInput) && 'outside-range',
							date === todayKey && 'is-today'
						]}
						aria-label={`${formatLongDate(date)}${eventsOnDate(date).length ? `, ${eventsOnDate(date).length} tasks` : ''}`}
					>
						<div class="calendar-day-head">
							<time class="calendar-day-num" datetime={date}>{Number(date.slice(8, 10))}</time>
							{#if date === todayKey}<span class="calendar-today-badge">Today</span>{/if}
							{#if eventsOnDate(date).length}<span class="day-count">{eventsOnDate(date).length}</span>{/if}
						</div>
						<div class="calendar-day-tasks">
							{#each eventsOnDate(date).slice(0, 3) as item (`${item.task.id}-${item.date}`)}
								<button
									class={`calendar-task-chip status-${item.task.status.toLowerCase()}${item.task.is_blocked ? ' blocked-event' : ''}`}
									type="button"
									title={eventDescription(item)}
									aria-label={eventDescription(item)}
									onclick={() => (selectedTaskId = item.task.id)}
								>
									<span class="chip-status-dot" aria-hidden="true"></span>
									<span class="prio" data-p={item.task.priority} aria-label={`Priority ${item.task.priority}`}>
										<i></i><i></i><i></i><i></i>
									</span>
									<span class="chip-title">{item.task.title} · {eventLabels(item) || 'Scheduled'}</span>
									<span class="chip-pts">
										{item.task.effort_points}pt{#if projectFilter === 'all'} · {projectName(item.task)}{/if}
									</span>
								</button>
							{/each}
							{#if eventsOnDate(date).length > 3}<span class="more-events">+{eventsOnDate(date).length - 3} more</span>{/if}
						</div>
					</section>
				{/each}
			</div>
		{/each}
		<p class="calendar-key">Priority bars · blocked tasks are marked · dates outside the selected range are dimmed</p>
	</section>
{:else}
	<section class="agenda-list" aria-label="Schedule agenda">
		{#each agendaDates as date (date)}
			<section class="agenda-group">
				<header class="group-head">
					<time class="group-code" datetime={date}>{formatLongDate(date)}</time>
					{#if date === todayKey}<span class="today-tag">Today</span>{/if}
					<span class="group-count">{eventsOnDate(date).length}</span>
				</header>
				<div class="rows">
					{#each eventsOnDate(date) as item (`${item.task.id}-${item.date}`)}
						<article class="row">
							<div class="row-glyph">
								<span class="prio" data-p={item.task.priority} aria-label={`Priority ${item.task.priority}`}>
									<i></i><i></i><i></i><i></i>
								</span>
							</div>
							<div class="row-main">
								<button class="row-title" type="button" onclick={() => (selectedTaskId = item.task.id)}>{item.task.title}</button>
								<div class="row-meta">
									<span>{eventLabels(item) || 'Scheduled'}</span>
									{#if projectFilter === 'all'}<span>{projectName(item.task)}</span>{/if}
									<span>Start {formatDate(item.task.start_date)}</span>
									<span>Due {formatDate(item.task.due_date)}</span>
									{#if item.task.target_release_date}<span>Release {formatDate(item.task.target_release_date)}</span>{/if}
								</div>
							</div>
							<div class="row-figs">
								<StatusBadge label={item.task.status.replaceAll('_', ' ')} tone={item.task.status === 'COMPLETED' ? 'good' : 'neutral'} />
							</div>
							<div class="row-action">
								{#if item.task.is_blocked}<StatusBadge label="Blocked" tone="danger" />{/if}
								<span class="mono">{item.task.effort_points} pts</span>
							</div>
						</article>
					{/each}
				</div>
			</section>
		{/each}
	</section>
{/if}
</div>

{#if selectedTaskId !== null}
	{#key selectedTaskId}
		<TaskDrawer
			taskId={selectedTaskId}
			onClose={() => (selectedTaskId = null)}
			onUpdated={taskUpdated}
			onDeleted={taskDeleted}
		/>
	{/key}
{/if}

<style>
	.schedule-head,
	.view-toggle,
	.schedule-controls,
	.period-controls,
	.range-form,
	.filter-panel,
	.status-filters,
	.weekday-row,
	.day-heading,
	.day-events,
	.agenda-date,
	.agenda-badges,
	.agenda-meta {
		display: flex;
	}

	.schedule-head {
		align-items: end;
		justify-content: space-between;
		gap: 18px;
	}

	.view-toggle,
	.period-controls,
	.status-filters {
		align-items: center;
		gap: 6px;
	}

	.view-toggle .active {
		border-color: var(--accent);
		background: var(--accent-soft);
		color: var(--accent);
	}

	.schedule-controls {
		align-items: end;
		justify-content: space-between;
		flex-wrap: wrap;
		gap: 16px 24px;
		margin-bottom: 12px;
		padding: var(--row-pad);
	}

	.period-controls {
		min-height: 42px;
	}

	.icon-button {
		width: 38px;
		padding-right: 0;
		padding-left: 0;
		font-size: 1.25rem;
		line-height: 1;
	}

	.period-label {
		min-width: 180px;
		margin-left: 5px;
		font: 700 var(--fs-md) / 1.2 var(--font-display);
	}

	.range-form {
		align-items: end;
		gap: 8px;
	}

	.range-form .field,
	.project-filter {
		display: grid;
		min-width: 145px;
		gap: 4px;
	}

	.range-form .field span,
	.project-filter span {
		color: var(--ink-2);
		font-size: var(--fs-xs);
	}

	.range-form .input,
	.project-filter .select {
		min-height: 36px;
		padding: 6px 9px;
		font-size: var(--fs-xs);
	}

	.apply-button {
		min-height: 36px;
	}

	.filter-panel {
		align-items: center;
		flex-wrap: wrap;
		gap: 12px 20px;
		margin-bottom: 14px;
		padding: var(--row-pad);
	}

	.check-filter {
		display: inline-flex;
		align-items: center;
		gap: 7px;
		color: var(--ink-2);
		font-size: var(--fs-xs);
		white-space: nowrap;
	}

	.check-filter input {
		accent-color: var(--accent);
	}

	.status-filters {
		flex-wrap: wrap;
	}

	.status-filter,
	.show-all {
		min-height: 29px;
		padding: 5px 8px;
		border: 1px solid var(--line);
		border-radius: 999px;
		background: var(--surface);
		color: var(--ink-2);
		font-size: 0.66rem;
		line-height: 1;
	}

	.status-filter.selected {
		border-color: color-mix(in srgb, var(--accent) 45%, var(--line));
		background: var(--accent-soft);
		color: var(--accent);
	}

	.status-filter:hover,
	.show-all:hover {
		border-color: var(--accent);
	}

	.show-all {
		font-weight: 700;
	}

	.task-count {
		margin-left: auto;
		color: var(--ink-3);
		font: 500 var(--fs-xs) / 1.2 var(--font-mono);
		white-space: nowrap;
	}

	.date-note {
		margin-bottom: 12px;
		padding: 10px 12px;
		border-left: 2px solid var(--signal);
		background: var(--signal-soft);
		color: var(--ink-2);
		font-size: var(--fs-xs);
	}

	.month-area {
		overflow: hidden;
		padding: 10px;
	}

	.weekday-row,
	.month-grid {
		display: grid;
		grid-template-columns: repeat(7, minmax(0, 1fr));
	}

	.weekday-row {
		color: var(--ink-3);
		font-size: var(--fs-xs);
		font-weight: 650;
		text-align: center;
	}

	.weekday-row span {
		padding: 8px 4px;
	}

	.month-grid {
		border-top: 1px solid var(--line);
		border-left: 1px solid var(--line);
	}

	.day-cell {
		min-width: 0;
		min-height: 112px;
		padding: 7px;
		border-right: 1px solid var(--line);
		border-bottom: 1px solid var(--line);
		background: color-mix(in srgb, var(--surface) 88%, transparent);
	}

	.day-cell.outside-month {
		background: color-mix(in srgb, var(--sunken) 50%, var(--surface));
	}

	.day-cell.outside-range {
		opacity: 0.52;
	}

	.day-cell.is-today {
		box-shadow: inset 0 0 0 2px var(--accent);
	}

	.day-heading {
		align-items: center;
		justify-content: space-between;
		margin-bottom: 6px;
		color: var(--ink-2);
		font: 600 var(--fs-xs) / 1 var(--font-mono);
	}

	.day-count {
		display: inline-grid;
		min-width: 19px;
		height: 19px;
		place-items: center;
		border-radius: 999px;
		background: var(--sunken);
		color: var(--ink-2);
		font: 600 0.62rem / 1 var(--font-mono);
	}

	.day-events {
		align-items: stretch;
		flex-direction: column;
		gap: 3px;
	}

	.calendar-event {
		display: flex;
		min-width: 0;
		align-items: center;
		gap: 4px;
		padding: 4px 5px;
		border: 0;
		border-left: 2px solid var(--accent);
		border-radius: var(--r-sm);
		background: var(--accent-soft);
		color: var(--ink);
		font-size: 0.63rem;
		line-height: 1.2;
		text-align: left;
	}

	.calendar-event:hover {
		background: color-mix(in srgb, var(--accent) 18%, var(--surface));
	}

	.calendar-event.blocked-event {
		border-left-color: var(--danger);
	}

	.priority-mark {
		display: inline-grid;
		width: 16px;
		height: 16px;
		flex: 0 0 16px;
		place-items: center;
		border-radius: 50%;
		background: var(--signal-soft);
		color: var(--signal);
		font: 700 0.58rem / 1 var(--font-mono);
	}

	.event-title {
		display: block;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.event-content {
		display: block;
		min-width: 0;
		overflow: hidden;
	}

	.event-meta {
		display: block;
		overflow: hidden;
		color: var(--ink-2);
		font-size: 0.56rem;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.calendar-event.event-start {
		border-top-left-radius: var(--r);
		border-bottom-left-radius: var(--r);
	}

	.calendar-event.event-end {
		border-top-right-radius: var(--r);
		border-bottom-right-radius: var(--r);
	}

	.calendar-event.event-continuation {
		border-left: 0;
		border-radius: 0;
		padding-left: 3px;
	}

	.event-marker {
		display: block;
		color: var(--accent);
		font-size: 0.53rem;
		font-weight: 650;
	}

	.blocked-mark {
		display: inline-grid;
		width: 14px;
		height: 14px;
		flex: 0 0 14px;
		place-items: center;
		border-radius: 50%;
		background: var(--danger-soft);
		color: var(--danger);
		font: 700 0.6rem / 1 var(--font-mono);
	}

	.more-events {
		padding: 2px 4px;
		color: var(--accent);
		font-size: 0.62rem;
		font-weight: 650;
	}

	.calendar-key {
		margin-top: 9px;
		color: var(--ink-3);
		font-size: 0.66rem;
	}

	.agenda-list {
		display: grid;
		gap: 20px;
	}

	.agenda-day {
		display: grid;
		grid-template-columns: minmax(130px, 185px) minmax(0, 1fr);
		gap: 12px;
	}

	.agenda-date {
		position: sticky;
		top: calc(var(--header-h) + 10px);
		height: max-content;
		align-items: center;
		flex-wrap: wrap;
		gap: 7px;
		padding: 12px 5px;
		color: var(--ink-2);
		font: 650 var(--fs-sm) / 1.3 var(--font-display);
	}

	.today-tag {
		padding: 3px 6px;
		border-radius: 999px;
		background: var(--accent-soft);
		color: var(--accent);
		font: 600 0.62rem / 1 var(--font-mono);
	}

	.agenda-items {
		display: grid;
		gap: 7px;
	}

	.agenda-item {
		display: grid;
		grid-template-columns: minmax(85px, 115px) minmax(0, 1fr);
		align-items: start;
		gap: 12px;
		padding: var(--row-pad);
	}

	.agenda-date-kind {
		padding-top: 3px;
		color: var(--accent);
		font: 600 0.67rem / 1.3 var(--font-mono);
	}

	.agenda-task {
		display: grid;
		min-width: 0;
		gap: 7px;
	}

	.agenda-badges,
	.agenda-meta {
		align-items: center;
		flex-wrap: wrap;
		gap: 5px;
	}

	.agenda-title {
		justify-self: start;
		padding: 0;
		border: 0;
		background: none;
		color: var(--ink);
		font: 700 var(--fs-sm) / 1.3 var(--font-display);
		text-align: left;
	}

	.agenda-title:hover {
		color: var(--accent);
		text-decoration: underline;
	}

	.agenda-meta {
		gap: 6px 14px;
		color: var(--ink-3);
		font-size: var(--fs-xs);
	}

	@media (max-width: 900px) {
		.schedule-controls {
			align-items: stretch;
		}

		.range-form {
			flex-wrap: wrap;
		}

		.agenda-day {
			grid-template-columns: 145px minmax(0, 1fr);
		}
	}

	@media (max-width: 680px) {
		.schedule-head {
			align-items: start;
			flex-direction: column;
		}

		.schedule-controls {
			display: grid;
			grid-template-columns: minmax(0, 1fr);
			gap: 12px;
		}

		.period-label {
			min-width: 0;
			flex: 1;
			font-size: var(--fs-sm);
		}

		.range-form {
			display: grid;
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}

		.range-form .field {
			min-width: 0;
		}

		.apply-button {
			grid-column: 1 / -1;
		}

		.project-filter {
			min-width: 0;
		}

		.task-count {
			width: 100%;
			margin-left: 0;
		}

		.month-area {
			overflow-x: auto;
			padding: 7px;
		}

		.weekday-row,
		.month-grid {
			min-width: 700px;
		}

		.day-cell {
			min-height: 98px;
			padding: 5px;
		}

		.agenda-day {
			grid-template-columns: minmax(0, 1fr);
			gap: 4px;
		}

		.agenda-date {
			position: static;
			padding: 5px 0;
		}

		.agenda-item {
			grid-template-columns: minmax(0, 1fr);
			gap: 6px;
		}
	}
</style>
